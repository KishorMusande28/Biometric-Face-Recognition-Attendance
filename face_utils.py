import cv2
import numpy as np
import json
from datetime import datetime, time
from scipy.spatial.distance import cosine

THRESHOLD = 0.50
LATE_CUTOFF = time(9, 15)

# OpenCV face detector
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
)

def get_face_embedding(frame):
    try:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80)
        )

        if len(faces) == 0:
            print("No face detected")
            return None

        # Sabat motha face ghya
        x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
        face_roi = cv2.resize(frame[y:y+h, x:x+w], (128, 128))

        # Flatten karून embedding banav
        embedding = face_roi.flatten().astype(np.float32)
        
        # Normalize kar
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm

        return embedding.tolist()

    except Exception as e:
        print(f"Embedding error: {e}")
        return None

def recognize_face(frame, mysql, status):
    try:
        embedding = get_face_embedding(frame)
        if embedding is None:
            return {'success': False, 'message': 'Face not detected'}

        cur = mysql.connection.cursor()
        cur.execute("""
            SELECT id, name, roll_number, department, face_embedding
            FROM students
            WHERE is_active=1 AND face_embedding IS NOT NULL
        """)
        students = cur.fetchall()
        cur.close()

        if not students:
            return {'success': False, 'message': 'No students registered'}

        best_match = None
        best_distance = float('inf')

        for student in students:
            try:
                stored_emb = json.loads(student['face_embedding'])
                distance = cosine(
                    np.array(embedding),
                    np.array(stored_emb)
                )
                print(f"Student: {student['name']} → Distance: {distance:.4f}")

                if distance < best_distance:
                    best_distance = distance
                    best_match = student

            except Exception as e:
                print(f"Compare error: {e}")
                continue

        print(f"\nBest: {best_match['name']} → {best_distance:.4f} (Threshold: {THRESHOLD})")

        if best_distance > THRESHOLD:
            return {'success': False, 'message': 'Face not recognized'}

        # Already marked today?
        cur = mysql.connection.cursor()
        cur.execute("""
            SELECT id FROM attendance
            WHERE student_id=%s AND DATE(timestamp)=CURDATE()
        """, (best_match['id'],))
        already = cur.fetchone()
        cur.close()

        if already:
            return {
                'success': True,
                'already_marked': True,
                'name': best_match['name'],
                'roll': best_match['roll_number'],
                'message': f"{best_match['name']} - Already marked today!"
            }

        

        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO attendance (student_id, status, timestamp)
            VALUES (%s, %s, NOW())
        """, (best_match['id'], status))
        mysql.connection.commit()
        cur.close()

        return {
            'success': True,
            'already_marked': False,
            'name': best_match['name'],
            'roll': best_match['roll_number'],
            'department': best_match['department'],
            'status': status,
            'message': f"✅ {best_match['name']} marked {status}!"
        }

    except Exception as e:
        print(f"Recognition error: {e}")
        return {'success': False, 'message': str(e)}

def register_face(frame):
    return get_face_embedding(frame)