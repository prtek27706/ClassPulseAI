"""
crud_records.py – CRUD for quiz scores, attendance, and learning history.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy.orm import Session

from backend.models import Attendance, AttendanceStatus, LearningHistory, QuizScore


# ===========================================================================
# Quiz Scores
# ===========================================================================

def add_quiz_score(
    session: Session,
    *,
    student_id: int,
    classroom_id: int,
    quiz_name: str,
    score: float,
    max_score: float = 100.0,
    notes: Optional[str] = None,
) -> QuizScore:
    """Record a quiz attempt."""
    if score < 0 or score > max_score:
        raise ValueError(
            f"Score {score} must be between 0 and max_score {max_score}."
        )
    record = QuizScore(
        student_id=student_id,
        classroom_id=classroom_id,
        quiz_name=quiz_name.strip(),
        score=score,
        max_score=max_score,
        notes=notes,
    )
    session.add(record)
    session.flush()
    return record


def get_quiz_scores_for_student(
    session: Session,
    student_id: int,
    *,
    classroom_id: Optional[int] = None,
    quiz_name: Optional[str] = None,
) -> list[QuizScore]:
    q = session.query(QuizScore).filter_by(student_id=student_id)
    if classroom_id is not None:
        q = q.filter_by(classroom_id=classroom_id)
    if quiz_name is not None:
        q = q.filter_by(quiz_name=quiz_name)
    return q.order_by(QuizScore.taken_at.desc()).all()


def get_quiz_scores_for_classroom(
    session: Session,
    classroom_id: int,
    *,
    quiz_name: Optional[str] = None,
) -> list[QuizScore]:
    q = session.query(QuizScore).filter_by(classroom_id=classroom_id)
    if quiz_name is not None:
        q = q.filter_by(quiz_name=quiz_name)
    return q.order_by(QuizScore.taken_at.desc()).all()


def update_quiz_score(
    session: Session,
    score_id: int,
    *,
    score: Optional[float] = None,
    notes: Optional[str] = None,
) -> QuizScore:
    record = session.get(QuizScore, score_id)
    if record is None:
        raise ValueError(f"No quiz score with id={score_id}.")
    if score is not None:
        if score < 0 or score > record.max_score:
            raise ValueError(f"Score {score} out of range [0, {record.max_score}].")
        record.score = score
    if notes is not None:
        record.notes = notes
    session.flush()
    return record


def delete_quiz_score(session: Session, score_id: int) -> None:
    record = session.get(QuizScore, score_id)
    if record is None:
        raise ValueError(f"No quiz score with id={score_id}.")
    session.delete(record)
    session.flush()


# ===========================================================================
# Attendance
# ===========================================================================

def record_attendance(
    session: Session,
    *,
    student_id: int,
    classroom_id: int,
    status: AttendanceStatus | str = AttendanceStatus.present,
    attendance_date: Optional[date] = None,
    notes: Optional[str] = None,
) -> Attendance:
    """
    Record or update attendance for a student on a given date.

    If a record already exists for that (student, classroom, date) combination
    it is updated in-place; otherwise a new row is created.
    """
    if isinstance(status, str):
        status = AttendanceStatus(status)

    target_date = attendance_date or date.today()

    existing = (
        session.query(Attendance)
        .filter_by(
            student_id=student_id,
            classroom_id=classroom_id,
            date=target_date,
        )
        .first()
    )
    if existing:
        existing.status = status
        if notes is not None:
            existing.notes = notes
        existing.recorded_at = datetime.utcnow()
        session.flush()
        return existing

    record = Attendance(
        student_id=student_id,
        classroom_id=classroom_id,
        date=target_date,
        status=status,
        notes=notes,
    )
    session.add(record)
    session.flush()
    return record


def get_attendance_for_student(
    session: Session,
    student_id: int,
    *,
    classroom_id: Optional[int] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
) -> list[Attendance]:
    q = session.query(Attendance).filter_by(student_id=student_id)
    if classroom_id is not None:
        q = q.filter_by(classroom_id=classroom_id)
    if from_date is not None:
        q = q.filter(Attendance.date >= from_date)
    if to_date is not None:
        q = q.filter(Attendance.date <= to_date)
    return q.order_by(Attendance.date.desc()).all()


def get_attendance_for_classroom_on_date(
    session: Session,
    classroom_id: int,
    attendance_date: date,
) -> list[Attendance]:
    return (
        session.query(Attendance)
        .filter_by(classroom_id=classroom_id, date=attendance_date)
        .all()
    )


def delete_attendance(session: Session, attendance_id: int) -> None:
    record = session.get(Attendance, attendance_id)
    if record is None:
        raise ValueError(f"No attendance record with id={attendance_id}.")
    session.delete(record)
    session.flush()


# ===========================================================================
# Learning History
# ===========================================================================

def log_learning_activity(
    session: Session,
    *,
    student_id: int,
    classroom_id: int,
    activity_type: str,
    resource_name: str,
    duration_sec: Optional[int] = None,
    completed: bool = False,
    extra_data: Optional[str] = None,
) -> LearningHistory:
    """Append a learning activity entry for a student."""
    record = LearningHistory(
        student_id=student_id,
        classroom_id=classroom_id,
        activity_type=activity_type.strip(),
        resource_name=resource_name.strip(),
        duration_sec=duration_sec,
        completed=completed,
        extra_data=extra_data,
    )
    session.add(record)
    session.flush()
    return record


def get_learning_history_for_student(
    session: Session,
    student_id: int,
    *,
    classroom_id: Optional[int] = None,
    activity_type: Optional[str] = None,
    completed_only: bool = False,
) -> list[LearningHistory]:
    q = session.query(LearningHistory).filter_by(student_id=student_id)
    if classroom_id is not None:
        q = q.filter_by(classroom_id=classroom_id)
    if activity_type is not None:
        q = q.filter_by(activity_type=activity_type)
    if completed_only:
        q = q.filter_by(completed=True)
    return q.order_by(LearningHistory.recorded_at.desc()).all()


def get_learning_history_for_classroom(
    session: Session,
    classroom_id: int,
    *,
    activity_type: Optional[str] = None,
) -> list[LearningHistory]:
    q = session.query(LearningHistory).filter_by(classroom_id=classroom_id)
    if activity_type is not None:
        q = q.filter_by(activity_type=activity_type)
    return q.order_by(LearningHistory.recorded_at.desc()).all()


def update_learning_activity(
    session: Session,
    record_id: int,
    *,
    duration_sec: Optional[int] = None,
    completed: Optional[bool] = None,
    extra_data: Optional[str] = None,
) -> LearningHistory:
    record = session.get(LearningHistory, record_id)
    if record is None:
        raise ValueError(f"No learning history record with id={record_id}.")
    if duration_sec is not None:
        record.duration_sec = duration_sec
    if completed is not None:
        record.completed = completed
    if extra_data is not None:
        record.extra_data = extra_data
    session.flush()
    return record


def delete_learning_activity(session: Session, record_id: int) -> None:
    record = session.get(LearningHistory, record_id)
    if record is None:
        raise ValueError(f"No learning history record with id={record_id}.")
    session.delete(record)
    session.flush()
