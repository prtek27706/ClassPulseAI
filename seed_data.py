"""
seed_data.py  --  Populate the ClassPulseAI database with demo data.

Run once:
    python seed_data.py

Creates:
    1 admin, 2 teachers, 5 students
    3 subjects (Math, Physics, Python)
    Attendance records for the past 5 days
    1 quiz per subject with 3 questions each
    Quiz results for all students
    Performance rows (auto-generated after quiz submission)
"""

import sys
import os

# Make sure db and auth can be imported from this folder
sys.path.insert(0, os.path.dirname(__file__))

import db
import auth

# -- Init --------------------------------------------------------------------

db.init_db()
db.seed_roles()
print("[ok] Schema ready")


# -- Helper ------------------------------------------------------------------

def make_user(username, password, full_name, email, role, **extra):
    pw = auth.hash_password(password)
    try:
        uid = db.create_user(username, pw, full_name, email, role)
    except Exception:
        # Already exists -- resolve user_id
        u = db.get_user_by_username(username)
        uid = u["user_id"] if u else None
    if uid is None:
        return None, None

    profile_id = None
    if role == "teacher":
        dept = extra.get("department", "General")
        try:
            profile_id = db.create_teacher(uid, dept)
        except Exception:
            t = db.get_teacher_by_user(uid)
            profile_id = t["teacher_id"] if t else None

    elif role == "student":
        try:
            profile_id = db.create_student(uid, extra["class_name"], extra["roll_no"])
        except Exception:
            s = db.get_student_by_user(uid)
            profile_id = s["student_id"] if s else None

    return uid, profile_id


# -- Users -------------------------------------------------------------------

_, _       = make_user("admin",    "Admin@123",   "Platform Admin",   "admin@classpulse.io",  "admin")

t1_uid, t1 = make_user("teacher1", "Teacher@123", "Alice Sharma",     "alice@classpulse.io",  "teacher", department="Mathematics")
t2_uid, t2 = make_user("teacher2", "Teacher@123", "Bob Verma",        "bob@classpulse.io",    "teacher", department="Science")

s_data = [
    ("student1", "Student@123", "Riya Patel",   "riya@student.io",   "10-A", "01"),
    ("student2", "Student@123", "Aman Khan",    "aman@student.io",   "10-A", "02"),
    ("student3", "Student@123", "Priya Nair",   "priya@student.io",  "10-A", "03"),
    ("student4", "Student@123", "Dev Singh",    "dev@student.io",    "10-B", "01"),
    ("student5", "Student@123", "Sara Thomas",  "sara@student.io",   "10-B", "02"),
]
students = []
for uname, pw, fname, email, cls, roll in s_data:
    _, sid = make_user(uname, pw, fname, email, "student", class_name=cls, roll_no=roll)
    students.append(sid)

print("[ok] Users seeded  | teachers: " + str([t1, t2]) + "  students: " + str(students))


# -- Subjects ----------------------------------------------------------------

def get_or_create_subject(name, teacher_id):
    rows = db.get_all_subjects()
    for r in rows:
        if r["subject_name"] == name:
            return r["subject_id"]
    return db.create_subject(name, teacher_id)


math_id    = get_or_create_subject("Mathematics", t1)
physics_id = get_or_create_subject("Physics",     t2)
python_id  = get_or_create_subject("Python",      t2)
print("[ok] Subjects: Math=" + str(math_id) + "  Physics=" + str(physics_id) + "  Python=" + str(python_id))


# -- Attendance --------------------------------------------------------------

from datetime import date, timedelta

today = date.today()
statuses = ["present", "present", "present", "absent", "late"]

for i, sid in enumerate(students):
    if sid is None:
        continue
    for day_offset in range(5):
        d      = (today - timedelta(days=day_offset)).isoformat()
        status = statuses[(i + day_offset) % len(statuses)]
        for subj in [math_id, physics_id, python_id]:
            db.mark_attendance(sid, subj, d, status)

print("[ok] Attendance seeded")


# -- Quizzes + Questions -----------------------------------------------------

def get_or_create_quiz(subject_id, title, total_marks):
    rows = db.get_quizzes_by_subject(subject_id)
    for r in rows:
        if r["title"] == title:
            return r["quiz_id"]
    return db.create_quiz(subject_id, title, total_marks)


q_math = get_or_create_quiz(math_id, "Algebra Basics", 30)
if not db.get_questions(q_math):
    db.add_question(q_math, "What is 2 + 2?",           "3",  "4",   "5",  "6",  "B", 10)
    db.add_question(q_math, "Solve: x + 5 = 12",        "6",  "7",   "8",  "9",  "B", 10)
    db.add_question(q_math, "What is the square of 9?", "72", "81",  "90", "64", "B", 10)

q_physics = get_or_create_quiz(physics_id, "Motion and Forces", 30)
if not db.get_questions(q_physics):
    db.add_question(q_physics, "Unit of force?",                 "Watt",   "Newton", "Joule", "Pascal", "B", 10)
    db.add_question(q_physics, "F = ma. What does F stand for?", "Mass",   "Force",  "Energy", "Power", "B", 10)
    db.add_question(q_physics, "Speed = Distance / ?",           "Mass",   "Force",  "Time",   "Area",  "C", 10)

q_python = get_or_create_quiz(python_id, "Python Fundamentals", 30)
if not db.get_questions(q_python):
    db.add_question(q_python, "Which keyword defines a function?", "class", "def",   "func", "lambda", "B", 10)
    db.add_question(q_python, "What does len() return?",           "Type",  "Value", "Length","Index", "C", 10)
    db.add_question(q_python, "Output of: print(2 ** 3)?",         "6",     "8",     "9",    "16",     "B", 10)

print("[ok] Quizzes: Math=" + str(q_math) + "  Physics=" + str(q_physics) + "  Python=" + str(q_python))


# -- Quiz Results ------------------------------------------------------------

# Vary answers so students get different scores
answer_sets = [
    {"1": "B", "2": "B", "3": "B"},   # all correct
    {"1": "B", "2": "B", "3": "A"},   # 2/3
    {"1": "B", "2": "A", "3": "A"},   # 1/3
    {"1": "A", "2": "A", "3": "A"},   # 0/3
    {"1": "B", "2": "B", "3": "B"},   # all correct
]

for quiz_id in [q_math, q_physics, q_python]:
    qs = db.get_questions(quiz_id)
    for i, sid in enumerate(students):
        if sid is None:
            continue
        raw_set = answer_sets[i % len(answer_sets)]
        answers = {str(qs[j]["question_id"]): v for j, (_, v) in enumerate(raw_set.items()) if j < len(qs)}
        try:
            db.submit_quiz(sid, quiz_id, answers)
        except Exception as e:
            print("  [skip] student=" + str(sid) + " quiz=" + str(quiz_id) + ": " + str(e))

print("[ok] Quiz results seeded (performance auto-generated)")
print("")
print("Seed complete. Run:  python app.py")
