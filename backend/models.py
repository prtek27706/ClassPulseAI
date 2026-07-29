"""
models.py – SQLAlchemy ORM models for the Classroom AI database.

Tables
------
users            – all accounts (teachers + students)
classrooms       – teacher-owned rooms
enrollments      – student ↔ classroom membership
quiz_scores      – per-student quiz results
attendance       – per-student daily attendance records
learning_history – per-student activity / resource-view log
"""

from __future__ import annotations

import enum
from datetime import datetime, date

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Date, DateTime,
    Enum as SAEnum, ForeignKey, UniqueConstraint, Text,
)
from sqlalchemy.orm import relationship, DeclarativeBase


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class Role(str, enum.Enum):
    teacher = "teacher"
    student = "student"


class AttendanceStatus(str, enum.Enum):
    present  = "present"
    absent   = "absent"
    late     = "late"
    excused  = "excused"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    """Unified account table for teachers and students."""

    __tablename__ = "users"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    username      = Column(String(80),  unique=True, nullable=False)
    email         = Column(String(120), unique=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    full_name     = Column(String(150), nullable=False)
    role          = Column(SAEnum(Role), nullable=False)
    is_active     = Column(Boolean, default=True, nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow, nullable=False)

    # relationships
    owned_classrooms = relationship(
        "Classroom", back_populates="teacher", cascade="all, delete-orphan"
    )
    enrollments      = relationship(
        "Enrollment", back_populates="student", cascade="all, delete-orphan"
    )
    quiz_scores      = relationship(
        "QuizScore", back_populates="student", cascade="all, delete-orphan"
    )
    attendances      = relationship(
        "Attendance", back_populates="student", cascade="all, delete-orphan"
    )
    learning_history = relationship(
        "LearningHistory", back_populates="student", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r} role={self.role}>"


class Classroom(Base):
    """A virtual classroom owned by a teacher."""

    __tablename__ = "classrooms"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    name        = Column(String(120), nullable=False)
    subject     = Column(String(120), nullable=True)
    description = Column(Text,        nullable=True)
    join_code   = Column(String(20),  unique=True, nullable=False)
    teacher_id  = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_active   = Column(Boolean, default=True, nullable=False)
    created_at  = Column(DateTime, default=datetime.utcnow, nullable=False)

    # relationships
    teacher     = relationship("User",       back_populates="owned_classrooms")
    enrollments = relationship(
        "Enrollment", back_populates="classroom", cascade="all, delete-orphan"
    )
    quiz_scores = relationship(
        "QuizScore", back_populates="classroom", cascade="all, delete-orphan"
    )
    attendances = relationship(
        "Attendance", back_populates="classroom", cascade="all, delete-orphan"
    )
    learning_history = relationship(
        "LearningHistory", back_populates="classroom", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Classroom id={self.id} name={self.name!r}>"


class Enrollment(Base):
    """Many-to-many link between students and classrooms."""

    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "classroom_id", name="uq_enrollment"),
    )

    id           = Column(Integer, primary_key=True, autoincrement=True)
    student_id   = Column(Integer, ForeignKey("users.id"),      nullable=False)
    classroom_id = Column(Integer, ForeignKey("classrooms.id"), nullable=False)
    enrolled_at  = Column(DateTime, default=datetime.utcnow,   nullable=False)
    is_active    = Column(Boolean, default=True,                nullable=False)

    student   = relationship("User",      back_populates="enrollments")
    classroom = relationship("Classroom", back_populates="enrollments")

    def __repr__(self) -> str:
        return f"<Enrollment student={self.student_id} classroom={self.classroom_id}>"


class QuizScore(Base):
    """A single quiz attempt by a student in a classroom."""

    __tablename__ = "quiz_scores"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    student_id   = Column(Integer, ForeignKey("users.id"),      nullable=False)
    classroom_id = Column(Integer, ForeignKey("classrooms.id"), nullable=False)
    quiz_name    = Column(String(150), nullable=False)
    score        = Column(Float,       nullable=False)
    max_score    = Column(Float,       nullable=False, default=100.0)
    taken_at     = Column(DateTime, default=datetime.utcnow, nullable=False)
    notes        = Column(Text, nullable=True)

    student   = relationship("User",      back_populates="quiz_scores")
    classroom = relationship("Classroom", back_populates="quiz_scores")

    def __repr__(self) -> str:
        return (
            f"<QuizScore student={self.student_id} quiz={self.quiz_name!r} "
            f"score={self.score}/{self.max_score}>"
        )


class Attendance(Base):
    """Daily attendance record for a student in a classroom."""

    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "classroom_id", "date", name="uq_attendance"
        ),
    )

    id           = Column(Integer, primary_key=True, autoincrement=True)
    student_id   = Column(Integer, ForeignKey("users.id"),      nullable=False)
    classroom_id = Column(Integer, ForeignKey("classrooms.id"), nullable=False)
    date         = Column(Date,    nullable=False, default=date.today)
    status       = Column(SAEnum(AttendanceStatus), nullable=False,
                          default=AttendanceStatus.present)
    notes        = Column(Text, nullable=True)
    recorded_at  = Column(DateTime, default=datetime.utcnow, nullable=False)

    student   = relationship("User",      back_populates="attendances")
    classroom = relationship("Classroom", back_populates="attendances")

    def __repr__(self) -> str:
        return (
            f"<Attendance student={self.student_id} "
            f"date={self.date} status={self.status}>"
        )


class LearningHistory(Base):
    """Tracks any learning activity a student performs."""

    __tablename__ = "learning_history"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    student_id    = Column(Integer, ForeignKey("users.id"),      nullable=False)
    classroom_id  = Column(Integer, ForeignKey("classrooms.id"), nullable=False)
    activity_type = Column(String(80),  nullable=False)   # e.g. "video", "quiz", "reading"
    resource_name = Column(String(200), nullable=False)
    duration_sec  = Column(Integer, nullable=True)         # seconds spent
    completed     = Column(Boolean, default=False, nullable=False)
    recorded_at   = Column(DateTime, default=datetime.utcnow, nullable=False)
    extra_data    = Column(Text, nullable=True)            # JSON string for flexible metadata

    student   = relationship("User",      back_populates="learning_history")
    classroom = relationship("Classroom", back_populates="learning_history")

    def __repr__(self) -> str:
        return (
            f"<LearningHistory student={self.student_id} "
            f"activity={self.activity_type!r} resource={self.resource_name!r}>"
        )
