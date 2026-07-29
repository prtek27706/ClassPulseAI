"""
crud_classrooms.py – CRUD + enrollment operations for classrooms.
"""

from __future__ import annotations

import random
import string
from typing import Optional

from sqlalchemy.orm import Session

from backend.models import Classroom, Enrollment, User, Role


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _generate_join_code(length: int = 8) -> str:
    """Return a random alphanumeric join code."""
    chars = string.ascii_uppercase + string.digits
    return "".join(random.choices(chars, k=length))


def _unique_join_code(session: Session) -> str:
    for _ in range(10):
        code = _generate_join_code()
        if not session.query(Classroom).filter_by(join_code=code).first():
            return code
    raise RuntimeError("Could not generate a unique join code – try again.")


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def create_classroom(
    session: Session,
    *,
    teacher_id: int,
    name: str,
    subject: Optional[str] = None,
    description: Optional[str] = None,
) -> Classroom:
    """
    Create a new classroom owned by *teacher_id*.

    Raises
    ------
    ValueError – if the user is not a teacher
    """
    teacher = session.get(User, teacher_id)
    if teacher is None:
        raise ValueError(f"No user with id={teacher_id}.")
    if teacher.role != Role.teacher:
        raise ValueError("Only teachers can create classrooms.")

    classroom = Classroom(
        name=name.strip(),
        subject=subject,
        description=description,
        join_code=_unique_join_code(session),
        teacher_id=teacher_id,
    )
    session.add(classroom)
    session.flush()
    return classroom


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------

def get_classroom_by_id(session: Session, classroom_id: int) -> Optional[Classroom]:
    return session.get(Classroom, classroom_id)


def get_classroom_by_join_code(session: Session, join_code: str) -> Optional[Classroom]:
    return session.query(Classroom).filter_by(join_code=join_code.upper()).first()


def list_classrooms_by_teacher(
    session: Session, teacher_id: int, *, active_only: bool = True
) -> list[Classroom]:
    q = session.query(Classroom).filter_by(teacher_id=teacher_id)
    if active_only:
        q = q.filter_by(is_active=True)
    return q.order_by(Classroom.name).all()


def list_classrooms_for_student(
    session: Session, student_id: int, *, active_only: bool = True
) -> list[Classroom]:
    """Return all classrooms a student is actively enrolled in."""
    q = (
        session.query(Classroom)
        .join(Enrollment, Enrollment.classroom_id == Classroom.id)
        .filter(
            Enrollment.student_id == student_id,
            Enrollment.is_active.is_(True),
        )
    )
    if active_only:
        q = q.filter(Classroom.is_active.is_(True))
    return q.order_by(Classroom.name).all()


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

def update_classroom(
    session: Session,
    classroom_id: int,
    *,
    name: Optional[str] = None,
    subject: Optional[str] = None,
    description: Optional[str] = None,
) -> Classroom:
    classroom = session.get(Classroom, classroom_id)
    if classroom is None:
        raise ValueError(f"No classroom with id={classroom_id}.")
    if name is not None:
        classroom.name = name.strip()
    if subject is not None:
        classroom.subject = subject
    if description is not None:
        classroom.description = description
    session.flush()
    return classroom


def archive_classroom(session: Session, classroom_id: int) -> None:
    """Soft-delete a classroom (marks it inactive)."""
    classroom = session.get(Classroom, classroom_id)
    if classroom is None:
        raise ValueError(f"No classroom with id={classroom_id}.")
    classroom.is_active = False
    session.flush()


def delete_classroom(session: Session, classroom_id: int) -> None:
    """Hard-delete a classroom and all its related records."""
    classroom = session.get(Classroom, classroom_id)
    if classroom is None:
        raise ValueError(f"No classroom with id={classroom_id}.")
    session.delete(classroom)
    session.flush()


# ---------------------------------------------------------------------------
# Enrollment
# ---------------------------------------------------------------------------

def enroll_student(
    session: Session,
    *,
    student_id: int,
    classroom_id: int,
) -> Enrollment:
    """
    Enroll *student_id* in *classroom_id*.

    If a soft-deleted enrollment already exists it is re-activated.

    Raises
    ------
    ValueError – if student is already active or user is not a student
    """
    student = session.get(User, student_id)
    if student is None:
        raise ValueError(f"No user with id={student_id}.")
    if student.role != Role.student:
        raise ValueError("Only students can be enrolled.")

    classroom = session.get(Classroom, classroom_id)
    if classroom is None:
        raise ValueError(f"No classroom with id={classroom_id}.")

    existing = (
        session.query(Enrollment)
        .filter_by(student_id=student_id, classroom_id=classroom_id)
        .first()
    )
    if existing:
        if existing.is_active:
            raise ValueError(
                f"Student {student_id} is already enrolled in classroom {classroom_id}."
            )
        existing.is_active = True
        session.flush()
        return existing

    enrollment = Enrollment(student_id=student_id, classroom_id=classroom_id)
    session.add(enrollment)
    session.flush()
    return enrollment


def enroll_by_join_code(
    session: Session,
    *,
    student_id: int,
    join_code: str,
) -> Enrollment:
    """Convenience wrapper: enroll using a classroom join code."""
    classroom = get_classroom_by_join_code(session, join_code)
    if classroom is None:
        raise ValueError(f"No active classroom with join code {join_code!r}.")
    if not classroom.is_active:
        raise ValueError("This classroom is no longer active.")
    return enroll_student(session, student_id=student_id, classroom_id=classroom.id)


def unenroll_student(
    session: Session,
    *,
    student_id: int,
    classroom_id: int,
) -> None:
    """Soft-remove a student from a classroom."""
    enrollment = (
        session.query(Enrollment)
        .filter_by(student_id=student_id, classroom_id=classroom_id, is_active=True)
        .first()
    )
    if enrollment is None:
        raise ValueError(
            f"No active enrollment for student {student_id} "
            f"in classroom {classroom_id}."
        )
    enrollment.is_active = False
    session.flush()


def list_students_in_classroom(
    session: Session, classroom_id: int
) -> list[User]:
    """Return all actively enrolled students in a classroom."""
    return (
        session.query(User)
        .join(Enrollment, Enrollment.student_id == User.id)
        .filter(
            Enrollment.classroom_id == classroom_id,
            Enrollment.is_active.is_(True),
        )
        .order_by(User.full_name)
        .all()
    )
