"""
db.py  —  SQLite data-access layer for ClassPulseAI.
All SQL lives here; app.py imports only the public functions.

Tables (defined in init_db):
    roles, users, sessions, teachers, students, subjects,
    attendance, quiz, questions, quiz_results, performance
"""

import sqlite3
import os
from datetime import datetime, date, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "classpulse.db")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ── Schema ────────────────────────────────────────────────────────────────────

def init_db() -> None:
    """Create all tables if they do not already exist."""
    with _connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS roles (
                role_id     INTEGER PRIMARY KEY AUTOINCREMENT,
                role_name   TEXT    NOT NULL UNIQUE,
                description TEXT
            );

            CREATE TABLE IF NOT EXISTS users (
                user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                full_name     TEXT,
                email         TEXT    UNIQUE,
                role_id       INTEGER NOT NULL REFERENCES roles(role_id),
                is_active     INTEGER NOT NULL DEFAULT 1,
                created_at    TEXT    NOT NULL,
                last_login    TEXT
            );

            CREATE TABLE IF NOT EXISTS sessions (
                session_id  TEXT PRIMARY KEY,
                user_id     INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                created_at  TEXT    NOT NULL,
                expires_at  TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS teachers (
                teacher_id  INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL UNIQUE
                                REFERENCES users(user_id) ON DELETE CASCADE,
                department  TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS students (
                student_id  INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL UNIQUE
                                REFERENCES users(user_id) ON DELETE CASCADE,
                class       TEXT    NOT NULL,
                roll_no     TEXT    NOT NULL,
                UNIQUE (class, roll_no)
            );

            CREATE TABLE IF NOT EXISTS subjects (
                subject_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_name TEXT    NOT NULL,
                teacher_id   INTEGER REFERENCES teachers(teacher_id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS attendance (
                attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id    INTEGER NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
                subject_id    INTEGER NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
                date          TEXT    NOT NULL,
                status        TEXT    NOT NULL CHECK (status IN ('present','absent','late')),
                UNIQUE (student_id, subject_id, date)
            );

            CREATE TABLE IF NOT EXISTS quiz (
                quiz_id      INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id   INTEGER REFERENCES subjects(subject_id) ON DELETE SET NULL,
                title        TEXT    NOT NULL,
                total_marks  INTEGER NOT NULL DEFAULT 100,
                created_at   TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS questions (
                question_id    INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id        INTEGER NOT NULL REFERENCES quiz(quiz_id) ON DELETE CASCADE,
                question_text  TEXT    NOT NULL,
                option_a       TEXT    NOT NULL,
                option_b       TEXT    NOT NULL,
                option_c       TEXT,
                option_d       TEXT,
                correct_option TEXT    NOT NULL CHECK (correct_option IN ('A','B','C','D')),
                marks          INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS quiz_results (
                result_id  INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
                quiz_id    INTEGER NOT NULL REFERENCES quiz(quiz_id)    ON DELETE CASCADE,
                score      REAL    NOT NULL DEFAULT 0,
                taken_at   TEXT    NOT NULL,
                UNIQUE (student_id, quiz_id)
            );

            CREATE TABLE IF NOT EXISTS performance (
                student_id     INTEGER NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
                subject_id     INTEGER NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
                average        REAL    NOT NULL DEFAULT 0,
                weak_topics    TEXT,
                recommendation TEXT,
                PRIMARY KEY (student_id, subject_id)
            );
        """)


# ── Roles ─────────────────────────────────────────────────────────────────────

def seed_roles() -> None:
    """Insert the three base roles if they don't already exist."""
    with _connect() as conn:
        for name, desc in [
            ("admin",   "Platform administrator"),
            ("teacher", "Classroom teacher"),
            ("student", "Enrolled student"),
        ]:
            conn.execute(
                "INSERT OR IGNORE INTO roles (role_name, description) VALUES (?,?)",
                (name, desc),
            )


def get_role_id(role_name: str) -> int | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT role_id FROM roles WHERE role_name=?", (role_name,)
        ).fetchone()
        return row["role_id"] if row else None


# ── Users ─────────────────────────────────────────────────────────────────────

def create_user(username, password_hash, full_name, email, role_name) -> int:
    role_id = get_role_id(role_name)
    if role_id is None:
        raise ValueError(f"Unknown role: {role_name}")
    now = datetime.utcnow().isoformat()
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, full_name, email, role_id, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (username, password_hash, full_name, email or None, role_id, now),
        )
        return cur.lastrowid


def get_user_by_username(username: str):
    with _connect() as conn:
        return conn.execute(
            "SELECT u.*, r.role_name FROM users u "
            "JOIN roles r ON r.role_id = u.role_id "
            "WHERE u.username=?",
            (username,),
        ).fetchone()


def get_user_by_id(user_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT u.*, r.role_name FROM users u "
            "JOIN roles r ON r.role_id = u.role_id "
            "WHERE u.user_id=?",
            (user_id,),
        ).fetchone()


def update_last_login(user_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE users SET last_login=? WHERE user_id=?",
            (datetime.utcnow().isoformat(), user_id),
        )


def get_all_users():
    with _connect() as conn:
        return conn.execute(
            "SELECT u.user_id, u.username, u.full_name, u.email, "
            "       r.role_name, u.is_active, u.created_at, u.last_login "
            "FROM users u JOIN roles r ON r.role_id = u.role_id "
            "ORDER BY u.user_id"
        ).fetchall()


def set_user_active(user_id: int, is_active: bool) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE users SET is_active=? WHERE user_id=?",
            (1 if is_active else 0, user_id),
        )


def delete_user(user_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM users WHERE user_id=?", (user_id,))


# ── Sessions ──────────────────────────────────────────────────────────────────

def create_session(session_id: str, user_id: int, ttl_hours: int = 8) -> None:
    now    = datetime.utcnow()
    exp    = now + timedelta(hours=ttl_hours)
    with _connect() as conn:
        conn.execute(
            "INSERT INTO sessions (session_id, user_id, created_at, expires_at) VALUES (?,?,?,?)",
            (session_id, user_id, now.isoformat(), exp.isoformat()),
        )


def get_session(session_id: str):
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM sessions WHERE session_id=?", (session_id,)
        ).fetchone()


def delete_session(session_id: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM sessions WHERE session_id=?", (session_id,))


def purge_expired_sessions() -> None:
    with _connect() as conn:
        conn.execute(
            "DELETE FROM sessions WHERE expires_at < ?",
            (datetime.utcnow().isoformat(),),
        )


# ── Teachers ──────────────────────────────────────────────────────────────────

def create_teacher(user_id: int, department: str) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO teachers (user_id, department) VALUES (?,?)",
            (user_id, department),
        )
        return cur.lastrowid


def get_teacher_by_user(user_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT t.*, u.full_name, u.email FROM teachers t "
            "JOIN users u ON u.user_id = t.user_id "
            "WHERE t.user_id=?",
            (user_id,),
        ).fetchone()


def get_all_teachers():
    with _connect() as conn:
        return conn.execute(
            "SELECT t.teacher_id, t.department, u.user_id, u.full_name, u.email "
            "FROM teachers t JOIN users u ON u.user_id = t.user_id "
            "ORDER BY u.full_name"
        ).fetchall()


# ── Students ──────────────────────────────────────────────────────────────────

def create_student(user_id: int, class_name: str, roll_no: str) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO students (user_id, class, roll_no) VALUES (?,?,?)",
            (user_id, class_name, roll_no),
        )
        return cur.lastrowid


def get_student_by_user(user_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT s.*, u.full_name, u.email FROM students s "
            "JOIN users u ON u.user_id = s.user_id "
            "WHERE s.user_id=?",
            (user_id,),
        ).fetchone()


def get_student_by_id(student_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT s.*, u.full_name, u.email FROM students s "
            "JOIN users u ON u.user_id = s.user_id "
            "WHERE s.student_id=?",
            (student_id,),
        ).fetchone()


def get_all_students():
    with _connect() as conn:
        return conn.execute(
            "SELECT s.student_id, s.class, s.roll_no, u.user_id, u.full_name, u.email "
            "FROM students s JOIN users u ON u.user_id = s.user_id "
            "ORDER BY s.class, s.roll_no"
        ).fetchall()


def get_students_by_class(class_name: str):
    with _connect() as conn:
        return conn.execute(
            "SELECT s.student_id, s.class, s.roll_no, u.full_name, u.email "
            "FROM students s JOIN users u ON u.user_id = s.user_id "
            "WHERE s.class=? ORDER BY s.roll_no",
            (class_name,),
        ).fetchall()


# ── Subjects ──────────────────────────────────────────────────────────────────

def create_subject(subject_name: str, teacher_id: int | None = None) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO subjects (subject_name, teacher_id) VALUES (?,?)",
            (subject_name, teacher_id),
        )
        return cur.lastrowid


def get_all_subjects():
    with _connect() as conn:
        return conn.execute(
            "SELECT s.subject_id, s.subject_name, s.teacher_id, u.full_name AS teacher_name "
            "FROM subjects s "
            "LEFT JOIN teachers t ON t.teacher_id = s.teacher_id "
            "LEFT JOIN users    u ON u.user_id    = t.user_id "
            "ORDER BY s.subject_name"
        ).fetchall()


def get_subject(subject_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT s.subject_id, s.subject_name, s.teacher_id, u.full_name AS teacher_name "
            "FROM subjects s "
            "LEFT JOIN teachers t ON t.teacher_id = s.teacher_id "
            "LEFT JOIN users    u ON u.user_id    = t.user_id "
            "WHERE s.subject_id=?",
            (subject_id,),
        ).fetchone()


def update_subject(subject_id: int, subject_name: str, teacher_id: int | None) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE subjects SET subject_name=?, teacher_id=? WHERE subject_id=?",
            (subject_name, teacher_id, subject_id),
        )


def delete_subject(subject_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM subjects WHERE subject_id=?", (subject_id,))


def get_subjects_by_teacher(teacher_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT subject_id, subject_name FROM subjects WHERE teacher_id=?",
            (teacher_id,),
        ).fetchall()


# ── Attendance ────────────────────────────────────────────────────────────────

def mark_attendance(student_id: int, subject_id: int, date_str: str, status: str) -> int:
    """Insert or replace an attendance record. Returns attendance_id."""
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO attendance (student_id, subject_id, date, status) VALUES (?,?,?,?) "
            "ON CONFLICT(student_id, subject_id, date) DO UPDATE SET status=excluded.status",
            (student_id, subject_id, date_str, status),
        )
        return cur.lastrowid


def get_attendance_by_subject(subject_id: int, date_str: str | None = None):
    sql = (
        "SELECT a.attendance_id, a.student_id, a.subject_id, a.date, a.status, "
        "       u.full_name AS student_name, s.roll_no "
        "FROM attendance a "
        "JOIN students s ON s.student_id = a.student_id "
        "JOIN users    u ON u.user_id    = s.user_id "
        "WHERE a.subject_id=?"
    )
    params = [subject_id]
    if date_str:
        sql += " AND a.date=?"
        params.append(date_str)
    sql += " ORDER BY a.date DESC, s.roll_no"
    with _connect() as conn:
        return conn.execute(sql, params).fetchall()


def get_attendance_by_student(student_id: int, subject_id: int | None = None):
    sql = (
        "SELECT a.attendance_id, a.student_id, a.subject_id, a.date, a.status, "
        "       sub.subject_name "
        "FROM attendance a "
        "JOIN subjects sub ON sub.subject_id = a.subject_id "
        "WHERE a.student_id=?"
    )
    params = [student_id]
    if subject_id:
        sql += " AND a.subject_id=?"
        params.append(subject_id)
    sql += " ORDER BY a.date DESC"
    with _connect() as conn:
        return conn.execute(sql, params).fetchall()


def get_attendance_summary(student_id: int, subject_id: int) -> dict:
    """Return total, present, absent, late counts and attendance % for one student/subject."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM attendance "
            "WHERE student_id=? AND subject_id=? GROUP BY status",
            (student_id, subject_id),
        ).fetchall()
    counts = {"present": 0, "absent": 0, "late": 0}
    for r in rows:
        counts[r["status"]] = r["cnt"]
    total = sum(counts.values())
    pct   = round((counts["present"] + counts["late"]) / total * 100, 1) if total else 0
    return {**counts, "total": total, "attendance_pct": pct}


# ── Quiz ──────────────────────────────────────────────────────────────────────

def create_quiz(subject_id: int, title: str, total_marks: int = 100) -> int:
    now = datetime.utcnow().isoformat()
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO quiz (subject_id, title, total_marks, created_at) VALUES (?,?,?,?)",
            (subject_id, title, total_marks, now),
        )
        return cur.lastrowid


def get_quiz(quiz_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT q.*, s.subject_name FROM quiz q "
            "LEFT JOIN subjects s ON s.subject_id = q.subject_id "
            "WHERE q.quiz_id=?",
            (quiz_id,),
        ).fetchone()


def get_quizzes_by_subject(subject_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM quiz WHERE subject_id=? ORDER BY created_at DESC",
            (subject_id,),
        ).fetchall()


def get_all_quizzes():
    with _connect() as conn:
        return conn.execute(
            "SELECT q.quiz_id, q.title, q.total_marks, q.created_at, "
            "       s.subject_name "
            "FROM quiz q LEFT JOIN subjects s ON s.subject_id = q.subject_id "
            "ORDER BY q.created_at DESC"
        ).fetchall()


def delete_quiz(quiz_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM quiz WHERE quiz_id=?", (quiz_id,))


# ── Questions ─────────────────────────────────────────────────────────────────

def add_question(quiz_id, question_text, option_a, option_b,
                 option_c, option_d, correct_option, marks=1) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO questions "
            "(quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option, marks) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (quiz_id, question_text, option_a, option_b,
             option_c or None, option_d or None, correct_option.upper(), marks),
        )
        return cur.lastrowid


def get_questions(quiz_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM questions WHERE quiz_id=? ORDER BY question_id",
            (quiz_id,),
        ).fetchall()


def delete_question(question_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM questions WHERE question_id=?", (question_id,))


# ── Quiz Results ──────────────────────────────────────────────────────────────

def submit_quiz(student_id: int, quiz_id: int, answers: dict) -> dict:
    """
    Grade a quiz attempt.
    answers: {question_id: 'A'|'B'|'C'|'D'}
    Returns {score, total_marks, passed, result_id}.
    """
    with _connect() as conn:
        questions = conn.execute(
            "SELECT question_id, correct_option, marks FROM questions WHERE quiz_id=?",
            (quiz_id,),
        ).fetchall()
        quiz_row = conn.execute(
            "SELECT total_marks FROM quiz WHERE quiz_id=?", (quiz_id,)
        ).fetchone()
        if not quiz_row:
            raise ValueError("Quiz not found.")

        score = 0.0
        for q in questions:
            given = answers.get(str(q["question_id"]), "").upper()
            if given == q["correct_option"]:
                score += q["marks"]

        now = datetime.utcnow().isoformat()
        cur = conn.execute(
            "INSERT INTO quiz_results (student_id, quiz_id, score, taken_at) VALUES (?,?,?,?) "
            "ON CONFLICT(student_id, quiz_id) DO UPDATE SET score=excluded.score, taken_at=excluded.taken_at",
            (student_id, quiz_id, score, now),
        )
        result_id = cur.lastrowid

    _refresh_performance(student_id)
    return {
        "result_id":   result_id,
        "score":       score,
        "total_marks": quiz_row["total_marks"],
        "passed":      score >= quiz_row["total_marks"] * 0.5,
    }


def get_results_by_student(student_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT qr.result_id, qr.score, qr.taken_at, "
            "       q.title, q.total_marks, s.subject_name "
            "FROM quiz_results qr "
            "JOIN quiz     q ON q.quiz_id    = qr.quiz_id "
            "LEFT JOIN subjects s ON s.subject_id = q.subject_id "
            "WHERE qr.student_id=? ORDER BY qr.taken_at DESC",
            (student_id,),
        ).fetchall()


def get_results_by_quiz(quiz_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT qr.result_id, qr.score, qr.taken_at, "
            "       u.full_name AS student_name, st.roll_no "
            "FROM quiz_results qr "
            "JOIN students st ON st.student_id = qr.student_id "
            "JOIN users    u  ON u.user_id     = st.user_id "
            "WHERE qr.quiz_id=? ORDER BY qr.score DESC",
            (quiz_id,),
        ).fetchall()


# ── Performance ───────────────────────────────────────────────────────────────

def _refresh_performance(student_id: int) -> None:
    """Recalculate and upsert the performance row for every subject this student has results in."""
    with _connect() as conn:
        subject_rows = conn.execute(
            "SELECT DISTINCT q.subject_id FROM quiz_results qr "
            "JOIN quiz q ON q.quiz_id = qr.quiz_id "
            "WHERE qr.student_id=? AND q.subject_id IS NOT NULL",
            (student_id,),
        ).fetchall()

        for srow in subject_rows:
            subject_id = srow["subject_id"]
            results = conn.execute(
                "SELECT qr.score, q.total_marks FROM quiz_results qr "
                "JOIN quiz q ON q.quiz_id = qr.quiz_id "
                "WHERE qr.student_id=? AND q.subject_id=?",
                (student_id, subject_id),
            ).fetchall()
            if not results:
                continue
            avg = sum(r["score"] / r["total_marks"] * 100 for r in results) / len(results)
            weak_topics    = _compute_weak_topics(student_id, subject_id, conn)
            recommendation = _generate_recommendation(avg, weak_topics)
            conn.execute(
                "INSERT INTO performance (student_id, subject_id, average, weak_topics, recommendation) "
                "VALUES (?,?,?,?,?) "
                "ON CONFLICT(student_id, subject_id) DO UPDATE SET "
                "average=excluded.average, weak_topics=excluded.weak_topics, "
                "recommendation=excluded.recommendation",
                (student_id, subject_id, round(avg, 2), weak_topics, recommendation),
            )


def _compute_weak_topics(student_id: int, subject_id: int, conn: sqlite3.Connection) -> str:
    """
    Identify quiz titles where the student scored below 50%.
    Returns comma-separated quiz titles as 'weak topic' proxies.
    """
    rows = conn.execute(
        "SELECT q.title, qr.score, q.total_marks FROM quiz_results qr "
        "JOIN quiz q ON q.quiz_id = qr.quiz_id "
        "WHERE qr.student_id=? AND q.subject_id=?",
        (student_id, subject_id),
    ).fetchall()
    weak = [r["title"] for r in rows if r["score"] / r["total_marks"] < 0.5]
    return ", ".join(weak)


def _generate_recommendation(average: float, weak_topics: str) -> str:
    """Rule-based personalised recommendation based on average score."""
    if average >= 85:
        return "Excellent performance. Explore advanced topics and challenge yourself with harder problems."
    if average >= 70:
        return "Good performance. Review weak areas and practice consistently to reach mastery."
    if average >= 50:
        base = "Average performance. Focus on fundamentals."
        if weak_topics:
            base += f" Revisit: {weak_topics}."
        return base
    base = "Needs improvement. Seek teacher guidance immediately."
    if weak_topics:
        base += f" Struggling with: {weak_topics}."
    return base


def get_performance(student_id: int, subject_id: int | None = None):
    sql = (
        "SELECT p.student_id, p.subject_id, p.average, p.weak_topics, p.recommendation, "
        "       sub.subject_name, u.full_name AS student_name "
        "FROM performance p "
        "JOIN subjects sub ON sub.subject_id = p.subject_id "
        "JOIN students st  ON st.student_id  = p.student_id "
        "JOIN users    u   ON u.user_id      = st.user_id "
        "WHERE p.student_id=?"
    )
    params = [student_id]
    if subject_id:
        sql += " AND p.subject_id=?"
        params.append(subject_id)
    with _connect() as conn:
        return conn.execute(sql, params).fetchall()


def get_class_performance(subject_id: int):
    """Return performance rows for all students in a given subject."""
    with _connect() as conn:
        return conn.execute(
            "SELECT p.student_id, p.average, p.weak_topics, p.recommendation, "
            "       u.full_name AS student_name, st.roll_no, st.class "
            "FROM performance p "
            "JOIN students st ON st.student_id = p.student_id "
            "JOIN users    u  ON u.user_id     = st.user_id "
            "WHERE p.subject_id=? ORDER BY p.average DESC",
            (subject_id,),
        ).fetchall()


# ── Dashboard Stats ───────────────────────────────────────────────────────────

def get_dashboard_stats() -> dict:
    with _connect() as conn:
        today = date.today().isoformat()
        return {
            "total_students":     conn.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            "total_teachers":     conn.execute("SELECT COUNT(*) FROM teachers").fetchone()[0],
            "total_subjects":     conn.execute("SELECT COUNT(*) FROM subjects").fetchone()[0],
            "total_quizzes":      conn.execute("SELECT COUNT(*) FROM quiz").fetchone()[0],
            "quizzes_today":      conn.execute(
                "SELECT COUNT(*) FROM quiz WHERE DATE(created_at)=?", (today,)
            ).fetchone()[0],
            "attendance_today":   conn.execute(
                "SELECT COUNT(*) FROM attendance WHERE date=?", (today,)
            ).fetchone()[0],
            "avg_class_score":    conn.execute(
                "SELECT ROUND(AVG(average),1) FROM performance"
            ).fetchone()[0] or 0,
        }
