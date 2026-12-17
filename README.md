# 🎓 FaceAttend — Biometric Face Recognition Attendance System

Flask + OpenCV + DeepFace + MySQL | Complete Realtime Project

---

## 📁 Project Structure

```
face_attendance/
├── app.py                   ← Main Flask application
├── schema.sql               ← MySQL database setup
├── requirements.txt         ← Python dependencies
├── utils/
│   └── face_utils.py        ← DeepFace recognition logic
├── templates/
│   ├── base.html            ← Sidebar layout
│   ├── login.html           ← Admin login
│   ├── dashboard.html       ← Stats + weekly chart
│   ├── attendance.html      ← Live webcam scan
│   ├── students.html        ← Student list
│   ├── register_student.html← Face registration form
│   └── reports.html         ← Reports + CSV export
└── static/
    └── uploads/             ← Student photo storage
```

---

## ⚡ Step-by-Step Setup

### Step 1 — Install Python dependencies
```bash
pip install -r requirements.txt
```
> Note: DeepFace will auto-download the FaceNet model on first run (~90 MB).

### Step 2 — Setup MySQL database
```bash
mysql -u root -p < schema.sql
```
This creates the `face_attendance` database with all tables.

### Step 3 — Configure database in app.py
Edit these lines in `app.py`:
```python
app.config['MYSQL_USER']     = 'root'
app.config['MYSQL_PASSWORD'] = 'your_password'   # ← change this
```

### Step 4 — Run the application
```bash
python app.py
```
Open browser: **http://localhost:5000**

### Step 5 — Login
- Username: `admin`
- Password: `admin123`

---

## 🚀 How to Use

### Register a Student
1. Go to **Students → Register New Student**
2. Fill name, roll number, department, semester
3. Click **Start Camera** → position face → **Capture**
4. Click **Register Student**

### Mark Attendance
1. Go to **Live Scan**
2. Click **Start Camera**
3. Student stands in front of webcam
4. Click **Scan Face** (or enable **Auto Mode** for continuous scanning)
5. Attendance is logged automatically!

### View Reports
1. Go to **Reports**
2. Select date range and department
3. Click **Generate Report**
4. Download CSV if needed

---

## ⚙️ Configuration

In `utils/face_utils.py`:
```python
THRESHOLD   = 0.60    # Recognition threshold (0.5=strict, 0.7=lenient)
LATE_CUTOFF = time(9, 15)  # Late arrival cutoff time
```

In `app.py`:
```python
app.secret_key = 'change-this-in-production'
```

---

## 📦 Tech Stack

| Layer       | Technology            |
|------------|----------------------|
| Backend     | Python 3.10 + Flask  |
| Face AI     | DeepFace + FaceNet   |
| Vision      | OpenCV               |
| Database    | MySQL / PostgreSQL   |
| Frontend    | Bootstrap 5 + Tabler Icons |

---

## 🛡️ Security Notes (for production)
- Change `app.secret_key` to a random 32-char string
- Change default admin password immediately
- Use environment variables for DB credentials (python-dotenv)
- Enable HTTPS (use nginx + certbot)
- Store face embeddings encrypted

---

## 📞 Features Summary
- ✅ Real-time webcam face recognition
- ✅ Student registration with face capture
- ✅ Auto mode (scans every 3 seconds)
- ✅ Present / Late / Absent classification
- ✅ Dashboard with live stats
- ✅ 7-day attendance trend chart
- ✅ Date-range reports with CSV export
- ✅ Low attendance alerts (< 75%)
- ✅ Admin login system
- ✅ Duplicate detection (marks only once per day)
