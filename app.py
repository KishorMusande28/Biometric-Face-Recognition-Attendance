from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_mysqldb import MySQL
import cv2
import numpy as np
import base64
import os
import json
from dotenv import load_dotenv
from datetime import datetime, date
from functools import wraps
from utils.face_utils import register_face, recognize_face, get_face_embedding
load_dotenv(
    dotenv_path=os.path.join(os.path.dirname(__file__), '.env'),
    override=True
)
app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY')

# ─── MySQL Config ────────────────────────────────────────────────
app.config['MYSQL_HOST']     = 'localhost'
app.config['MYSQL_USER'] = 'faceapp'
app.config['MYSQL_PASSWORD'] = 'MyFaceApp@2026'
app.config['MYSQL_DB']       = 'face_attendance'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ─── Auth decorator ──────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'admin_logged_in' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

# ─── Auth Routes ─────────────────────────────────────────────────
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM admins WHERE username=%s AND password=MD5(%s)", (username, password))
        admin = cur.fetchone()
        cur.close()
        if admin:
            session['admin_logged_in'] = True
            session['admin_name'] = admin['name']
            return redirect(url_for('dashboard'))
        return render_template('login.html', error='Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─── Dashboard ───────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    cur = mysql.connection.cursor()
    today = date.today().strftime('%Y-%m-%d')

    cur.execute("SELECT COUNT(*) as total FROM students WHERE is_active=1")
    total = cur.fetchone()['total']

    cur.execute("SELECT COUNT(DISTINCT student_id) as present FROM attendance WHERE DATE(timestamp)=%s AND status='present'", (today,))
    present = cur.fetchone()['present']

    cur.execute("SELECT COUNT(DISTINCT student_id) as late FROM attendance WHERE DATE(timestamp)=%s AND status='late'", (today,))
    late = cur.fetchone()['late']

    absent = total - present - late

    cur.execute("""
        SELECT a.*, s.name, s.roll_number, s.department
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        WHERE DATE(a.timestamp) = %s
        ORDER BY a.timestamp DESC LIMIT 10
    """, (today,))
    recent = cur.fetchall()

    cur.execute("""
        SELECT DATE(timestamp) as day,
               COUNT(DISTINCT student_id) as count
        FROM attendance
        WHERE timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY DATE(timestamp)
        ORDER BY day
    """)
    weekly = cur.fetchall()
    cur.close()

    return render_template('dashboard.html',
        total=total, present=present, late=late, absent=absent,
        recent=recent, weekly=weekly, today=today,
        admin_name=session.get('admin_name'))

# ─── Live Attendance (Face Scan) ─────────────────────────────────
@app.route('/attendance')
@login_required
def attendance():
    return render_template('attendance.html')

@app.route('/api/recognize', methods=['POST'])
@login_required
def api_recognize():
  

    # Current Time
    now = datetime.now().time()

    # Attendance Timing
    attendance_start = datetime.strptime("10:00", "%H:%M").time()
    present_end = datetime.strptime("11:00", "%H:%M").time()
    late_end = datetime.strptime("12:00", "%H:%M").time()

    # Before 10:00
    if now < attendance_start:
        return jsonify({
            "success": False,
            "message": "Attendance will start at 10:00 AM."
        })

    # Present
    elif now <= present_end:
        status = "present"

    # Late
    elif now <= late_end:
        status = "late"

    # Closed
    else:
        return jsonify({
            "success": False,
            "message": "Attendance time is over."
        })

    # Image Processing
    data = request.get_json()
    img_data = data['image'].split(',')[1]
    img_bytes = base64.b64decode(img_data)
    img_array = np.frombuffer(img_bytes, dtype=np.uint8)
    frame = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

    result = recognize_face(frame, mysql, status)

    return jsonify(result)
# ─── Student Registration ─────────────────────────────────────────
@app.route('/students')
@login_required
def students():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM students WHERE is_active=1 ORDER BY name")
    all_students = cur.fetchall()
    cur.close()
    return render_template('students.html', students=all_students)

@app.route('/students/register', methods=['GET', 'POST'])
@login_required
def register_student():
    # ── GET: registration form/page दाखव ──
    if request.method == 'GET':
      
        return render_template('register_student.html')

    # ── POST: नवीन student database मध्ये save कर ──
    name        = request.form['name']
    roll_number = request.form['roll_number']
    department  = request.form['department']
    semester    = request.form['semester']
    email       = request.form['email']
    phone       = request.form['phone']
    img_data    = request.form['face_image']

    email = email.strip()

    cur = mysql.connection.cursor()
    cur.execute(
        "SELECT id FROM students WHERE LOWER(email) = LOWER(%s)",
        (email,)
    )
    existing_email = cur.fetchone()
    cur.close()

    if existing_email:
        return jsonify({
            'success': False,
            'message': 'This email is already registered!'
        })

    img_bytes  = base64.b64decode(img_data.split(',')[1])
    img_array  = np.frombuffer(img_bytes, dtype=np.uint8)
    frame      = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

    embedding = get_face_embedding(frame)
    if embedding is None:
        return jsonify({'success': False, 'message': 'Face not detected. Please try again.'})

    img_filename = f"{roll_number}_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
    img_path = os.path.join(UPLOAD_FOLDER, img_filename)
    cv2.imwrite(img_path, frame)

  
    embedding_list = embedding.tolist() if hasattr(embedding, 'tolist') else embedding

    cur = mysql.connection.cursor()
    try:
        cur.execute("""
            INSERT INTO students (name, roll_number, department, semester, email, phone, face_embedding, photo)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (name, roll_number, department, semester, email, phone,
              json.dumps(embedding_list), img_filename))

        mysql.connection.commit()
        cur.close()
        print("INSERT SUCCESS")
        return jsonify({'success': True, 'message': 'Student added successfully'})

    except Exception as e:
        mysql.connection.rollback()
        cur.close()
        print("DB ERROR:", e)
        return jsonify({'success': False, 'message': str(e)})


@app.route('/students/delete/<int:sid>', methods=['POST'])
@login_required
def delete_student(sid):
    cur = mysql.connection.cursor()
    cur.execute("UPDATE students SET is_active=0 WHERE id=%s", (sid,))
    mysql.connection.commit()
    cur.close()
    return jsonify({'success': True})


# ─── Reports ─────────────────────────────────────────────────────
@app.route('/reports')
@login_required
def reports():
    cur = mysql.connection.cursor()
    cur.execute("SELECT DISTINCT department FROM students WHERE is_active=1")
    departments = cur.fetchall()
    cur.close()
    return render_template('reports.html', departments=departments)

@app.route('/api/report', methods=['POST'])
@login_required
def api_report():
    data       = request.get_json()
    from_date  = data.get('from_date')
    to_date    = data.get('to_date')
    department = data.get('department', '')

    cur = mysql.connection.cursor()
    dept_filter = "AND s.department=%s" if department else ""
    params = [from_date, to_date]
    if department:
        params.append(department)

    cur.execute(f"""
        SELECT s.name, s.roll_number, s.department,
               COUNT(a.id) as days_present,
               ROUND(COUNT(a.id) /
                 GREATEST(DATEDIFF(%s, %s) + 1, 1) * 100, 1) as percentage
        FROM students s
        LEFT JOIN attendance a ON s.id = a.student_id
            AND DATE(a.timestamp) BETWEEN %s AND %s
            AND a.status IN ('present','late')
        WHERE s.is_active=1 {dept_filter}
        GROUP BY s.id
        ORDER BY percentage DESC
    """, [to_date, from_date, from_date, to_date] + ([department] if department else []))

    rows = cur.fetchall()
    cur.close()
    return jsonify(rows)

# ─── Alerts (low attendance) ──────────────────────────────────────
@app.route('/api/alerts')
@login_required
def api_alerts():
    threshold = request.args.get('threshold', 75, type=int)
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT s.name, s.roll_number, s.department, s.email,
               COUNT(a.id) as days_present,
               DATEDIFF(NOW(), MIN(a.timestamp)) as total_days,
               ROUND(COUNT(a.id) /
                 GREATEST(DATEDIFF(NOW(), s.created_at) + 1, 1) * 100, 1) as percentage
        FROM students s
        LEFT JOIN attendance a ON s.id = a.student_id AND a.status IN ('present','late')
        WHERE s.is_active=1
        GROUP BY s.id
        HAVING percentage < %s OR percentage IS NULL
        ORDER BY percentage ASC
    """, (threshold,))
    alerts = cur.fetchall()
    cur.close()
    return jsonify(alerts)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)