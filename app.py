"""
app.py  --  FastAPI REST backend for ClassPulseAI (Smart Classroom).

Run:
    pip install -r requirements.txt
    python app.py          (uses uvicorn)
  or:
    uvicorn app:app --reload --port 5000

Base URL: http://localhost:5000/api

Authentication:
    POST /api/auth/login   -> { token }
    All other endpoints require:
        Header:  Authorization: Bearer <token>

Roles:  admin | teacher | student
"""

from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import uvicorn

import auth
import db

# -- App setup ---------------------------------------------------------------

app = FastAPI(title="ClassPulseAI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

db.init_db()
db.seed_roles()


# -- Pydantic schemas --------------------------------------------------------

class LoginBody(BaseModel):
    username: str
    password: str

class CreateUserBody(BaseModel):
    username: str
    password: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    role: str
    department: Optional[str] = None   # teacher
    class_name: Optional[str] = None   # student
    roll_no: Optional[str] = None      # student

class ToggleActiveBody(BaseModel):
    is_active: bool

class SubjectBody(BaseModel):
    subject_name: str
    teacher_id: Optional[int] = None

class AttendanceRecord(BaseModel):
    student_id: int
    status: str  # present | absent | late

class AttendanceBulkBody(BaseModel):
    subject_id: int
    date: str
    records: list[AttendanceRecord]

class QuestionBody(BaseModel):
    question_text: str
    option_a: str
    option_b: str
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    correct_option: str
    marks: int = 1

class CreateQuizBody(BaseModel):
    subject_id: Optional[int] = None
    title: str
    total_marks: int = 100
    questions: list[QuestionBody] = []

class SubmitQuizBody(BaseModel):
    answers: dict[str, str]  # { "<question_id>": "A"|"B"|"C"|"D" }


# -- Auth helpers ------------------------------------------------------------

def _get_token(authorization: Optional[str] = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header.")
    return authorization[7:]


def _require_login(authorization: Optional[str] = Header(default=None)):
    token = _get_token(authorization)
    user  = auth.validate_session(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorised. Please log in.")
    return dict(user)


def _require_roles(*roles):
    def dep(authorization: Optional[str] = Header(default=None)):
        user = _require_login(authorization)
        if user["role_name"] not in roles:
            raise HTTPException(status_code=403, detail="Forbidden. Insufficient role.")
        return user
    return dep


def _row(r):
    return dict(r) if r else None

def _rows(rs):
    return [dict(r) for r in rs]


# -- Auth routes -------------------------------------------------------------

@app.post("/api/auth/login")
def login(body: LoginBody):
    user = db.get_user_by_username(body.username.strip())
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    if not user["is_active"]:
        raise HTTPException(status_code=403, detail="Account is disabled.")
    if not auth.verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    token = auth.create_session_for_user(user["user_id"])
    return {
        "ok": True,
        "token": token,
        "user": {
            "user_id":   user["user_id"],
            "username":  user["username"],
            "full_name": user["full_name"],
            "role":      user["role_name"],
        },
    }


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(default=None)):
    token = _get_token(authorization)
    auth.logout(token)
    return {"ok": True, "message": "Logged out."}


@app.get("/api/auth/me")
def me(user=Depends(_require_login)):
    profile = {
        "user_id":   user["user_id"],
        "username":  user["username"],
        "full_name": user["full_name"],
        "email":     user["email"],
        "role":      user["role_name"],
    }
    if user["role_name"] == "student":
        s = db.get_student_by_user(user["user_id"])
        if s:
            profile.update({"student_id": s["student_id"], "class": s["class"], "roll_no": s["roll_no"]})
    elif user["role_name"] == "teacher":
        t = db.get_teacher_by_user(user["user_id"])
        if t:
            profile.update({"teacher_id": t["teacher_id"], "department": t["department"]})
    return {"ok": True, "data": profile}


# -- Users (admin) -----------------------------------------------------------

@app.get("/api/users")
def list_users(user=Depends(_require_roles("admin"))):
    return {"ok": True, "data": _rows(db.get_all_users())}


@app.post("/api/users", status_code=201)
def create_user(body: CreateUserBody, user=Depends(_require_roles("admin"))):
    if not body.username or not body.password or not body.role:
        raise HTTPException(status_code=400, detail="username, password, and role are required.")
    try:
        pw_hash = auth.hash_password(body.password)
        uid     = db.create_user(body.username.strip(), pw_hash,
                                 body.full_name, body.email, body.role)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    if body.role == "teacher":
        db.create_teacher(uid, body.department or "General")
    elif body.role == "student":
        if not body.class_name or not body.roll_no:
            raise HTTPException(status_code=400, detail="class_name and roll_no required for students.")
        db.create_student(uid, body.class_name, body.roll_no)

    return {"ok": True, "user_id": uid}


@app.delete("/api/users/{uid}")
def delete_user(uid: int, user=Depends(_require_roles("admin"))):
    db.delete_user(uid)
    return {"ok": True, "message": "User deleted."}


@app.patch("/api/users/{uid}/active")
def toggle_user_active(uid: int, body: ToggleActiveBody, user=Depends(_require_roles("admin"))):
    db.set_user_active(uid, body.is_active)
    return {"ok": True, "message": "User status updated."}


# -- Teachers ----------------------------------------------------------------

@app.get("/api/teachers")
def list_teachers(user=Depends(_require_login)):
    return {"ok": True, "data": _rows(db.get_all_teachers())}


# -- Students ----------------------------------------------------------------

@app.get("/api/students")
def list_students(class_: Optional[str] = None, user=Depends(_require_login)):
    rows = db.get_students_by_class(class_) if class_ else db.get_all_students()
    return {"ok": True, "data": _rows(rows)}


@app.get("/api/students/{sid}")
def get_student(sid: int, user=Depends(_require_login)):
    s = db.get_student_by_id(sid)
    if not s:
        raise HTTPException(status_code=404, detail="Student not found.")
    return {"ok": True, "data": _row(s)}


# -- Subjects ----------------------------------------------------------------

@app.get("/api/subjects")
def list_subjects(user=Depends(_require_login)):
    return {"ok": True, "data": _rows(db.get_all_subjects())}


@app.get("/api/subjects/{sid}")
def get_subject(sid: int, user=Depends(_require_login)):
    s = db.get_subject(sid)
    if not s:
        raise HTTPException(status_code=404, detail="Subject not found.")
    return {"ok": True, "data": _row(s)}


@app.post("/api/subjects", status_code=201)
def create_subject(body: SubjectBody, user=Depends(_require_roles("admin", "teacher"))):
    if not body.subject_name.strip():
        raise HTTPException(status_code=400, detail="subject_name is required.")
    try:
        sid = db.create_subject(body.subject_name.strip(), body.teacher_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True, "subject_id": sid}


@app.put("/api/subjects/{sid}")
def update_subject(sid: int, body: SubjectBody, user=Depends(_require_roles("admin", "teacher"))):
    if not body.subject_name.strip():
        raise HTTPException(status_code=400, detail="subject_name is required.")
    db.update_subject(sid, body.subject_name.strip(), body.teacher_id)
    return {"ok": True, "message": "Subject updated."}


@app.delete("/api/subjects/{sid}")
def delete_subject(sid: int, user=Depends(_require_roles("admin"))):
    db.delete_subject(sid)
    return {"ok": True, "message": "Subject deleted."}


# -- Attendance --------------------------------------------------------------

@app.post("/api/attendance")
def mark_attendance(body: AttendanceBulkBody, user=Depends(_require_roles("admin", "teacher"))):
    saved = []
    for rec in body.records:
        if rec.status not in ("present", "absent", "late"):
            continue
        aid = db.mark_attendance(rec.student_id, body.subject_id, body.date, rec.status)
        saved.append({"student_id": rec.student_id, "attendance_id": aid, "status": rec.status})
    return {"ok": True, "saved": saved, "count": len(saved)}


@app.get("/api/attendance/subject/{subject_id}")
def get_attendance_subject(subject_id: int, date: Optional[str] = None,
                           user=Depends(_require_login)):
    return {"ok": True, "data": _rows(db.get_attendance_by_subject(subject_id, date))}


@app.get("/api/attendance/student/{student_id}")
def get_attendance_student(student_id: int, subject_id: Optional[int] = None,
                           user=Depends(_require_login)):
    return {"ok": True, "data": _rows(db.get_attendance_by_student(student_id, subject_id))}


@app.get("/api/attendance/summary/{student_id}/{subject_id}")
def attendance_summary(student_id: int, subject_id: int, user=Depends(_require_login)):
    return {"ok": True, "data": db.get_attendance_summary(student_id, subject_id)}


# -- Quizzes -----------------------------------------------------------------

@app.get("/api/quizzes")
def list_quizzes(subject_id: Optional[int] = None, user=Depends(_require_login)):
    rows = db.get_quizzes_by_subject(subject_id) if subject_id else db.get_all_quizzes()
    return {"ok": True, "data": _rows(rows)}


@app.get("/api/quizzes/{qid}")
def get_quiz(qid: int, user=Depends(_require_login)):
    q = db.get_quiz(qid)
    if not q:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    questions = db.get_questions(qid)
    data = _row(q)
    if user["role_name"] == "student":
        data["questions"] = [
            {k: v for k, v in dict(qq).items() if k != "correct_option"}
            for qq in questions
        ]
    else:
        data["questions"] = _rows(questions)
    return {"ok": True, "data": data}


@app.post("/api/quizzes", status_code=201)
def create_quiz(body: CreateQuizBody, user=Depends(_require_roles("admin", "teacher"))):
    if not body.title.strip():
        raise HTTPException(status_code=400, detail="title is required.")
    try:
        qid = db.create_quiz(body.subject_id, body.title.strip(), body.total_marks)
        for q in body.questions:
            db.add_question(qid, q.question_text, q.option_a, q.option_b,
                            q.option_c, q.option_d, q.correct_option, q.marks)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True, "quiz_id": qid}


@app.post("/api/quizzes/{qid}/questions", status_code=201)
def add_question(qid: int, body: QuestionBody, user=Depends(_require_roles("admin", "teacher"))):
    try:
        question_id = db.add_question(qid, body.question_text, body.option_a, body.option_b,
                                      body.option_c, body.option_d, body.correct_option, body.marks)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True, "question_id": question_id}


@app.delete("/api/quizzes/{qid}")
def delete_quiz(qid: int, user=Depends(_require_roles("admin", "teacher"))):
    db.delete_quiz(qid)
    return {"ok": True, "message": "Quiz deleted."}


@app.delete("/api/questions/{question_id}")
def delete_question(question_id: int, user=Depends(_require_roles("admin", "teacher"))):
    db.delete_question(question_id)
    return {"ok": True, "message": "Question deleted."}


# -- Quiz submission ---------------------------------------------------------

@app.post("/api/quizzes/{qid}/submit")
def submit_quiz(qid: int, body: SubmitQuizBody, user=Depends(_require_roles("student"))):
    student = db.get_student_by_user(user["user_id"])
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")
    try:
        result = db.submit_quiz(student["student_id"], qid, body.answers)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True, "data": result}


@app.get("/api/quizzes/{qid}/results")
def quiz_results(qid: int, user=Depends(_require_roles("admin", "teacher"))):
    return {"ok": True, "data": _rows(db.get_results_by_quiz(qid))}


@app.get("/api/students/{sid}/results")
def student_results(sid: int, user=Depends(_require_login)):
    if user["role_name"] == "student":
        s = db.get_student_by_user(user["user_id"])
        if not s or s["student_id"] != sid:
            raise HTTPException(status_code=403, detail="Forbidden.")
    return {"ok": True, "data": _rows(db.get_results_by_student(sid))}


# -- Performance & AI recommendations ----------------------------------------

@app.get("/api/performance/student/{sid}")
def student_performance(sid: int, subject_id: Optional[int] = None,
                        user=Depends(_require_login)):
    if user["role_name"] == "student":
        s = db.get_student_by_user(user["user_id"])
        if not s or s["student_id"] != sid:
            raise HTTPException(status_code=403, detail="Forbidden.")
    return {"ok": True, "data": _rows(db.get_performance(sid, subject_id))}


@app.get("/api/performance/subject/{subject_id}")
def class_performance(subject_id: int, user=Depends(_require_roles("admin", "teacher"))):
    return {"ok": True, "data": _rows(db.get_class_performance(subject_id))}


@app.get("/api/recommendations/{sid}")
def recommendations(sid: int, user=Depends(_require_login)):
    if user["role_name"] == "student":
        s = db.get_student_by_user(user["user_id"])
        if not s or s["student_id"] != sid:
            raise HTTPException(status_code=403, detail="Forbidden.")
    rows = db.get_performance(sid)
    result = [
        {
            "subject":        r["subject_name"],
            "average":        r["average"],
            "weak_topics":    r["weak_topics"],
            "recommendation": r["recommendation"],
        }
        for r in rows
    ]
    return {"ok": True, "data": result}


# -- Dashboard ---------------------------------------------------------------

@app.get("/api/dashboard")
def dashboard(user=Depends(_require_roles("admin", "teacher"))):
    return {"ok": True, "data": db.get_dashboard_stats()}


# -- Entry point -------------------------------------------------------------

if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=5000, reload=True)
