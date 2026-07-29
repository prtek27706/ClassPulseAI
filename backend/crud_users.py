"""
crud_users.py – CRUD operations for the User table.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from backend.models import User, Role


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------

def get_user_by_id(session: Session, user_id: int) -> Optional[User]:
    return session.get(User, user_id)


def get_user_by_username(session: Session, username: str) -> Optional[User]:
    return session.query(User).filter_by(username=username).first()


def get_user_by_email(session: Session, email: str) -> Optional[User]:
    return session.query(User).filter_by(email=email).first()


def list_users(
    session: Session,
    *,
    role: Optional[Role | str] = None,
    active_only: bool = True,
) -> list[User]:
    """Return users, optionally filtered by role and/or active status."""
    q = session.query(User)
    if active_only:
        q = q.filter_by(is_active=True)
    if role is not None:
        if isinstance(role, str):
            role = Role(role)
        q = q.filter_by(role=role)
    return q.order_by(User.full_name).all()


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

def update_user(
    session: Session,
    user_id: int,
    *,
    full_name: Optional[str] = None,
    email: Optional[str] = None,
) -> User:
    """Update mutable profile fields. Returns the updated User."""
    user = session.get(User, user_id)
    if user is None:
        raise ValueError(f"No user with id={user_id}.")
    if full_name is not None:
        user.full_name = full_name.strip()
    if email is not None:
        existing = session.query(User).filter_by(email=email).first()
        if existing and existing.id != user_id:
            raise RuntimeError(f"E-mail {email!r} is already in use.")
        user.email = email
    session.flush()
    return user


# ---------------------------------------------------------------------------
# Deactivate / Delete
# ---------------------------------------------------------------------------

def deactivate_user(session: Session, user_id: int) -> None:
    """Soft-delete: marks account as inactive instead of removing the row."""
    user = session.get(User, user_id)
    if user is None:
        raise ValueError(f"No user with id={user_id}.")
    user.is_active = False
    session.flush()


def delete_user(session: Session, user_id: int) -> None:
    """Hard-delete: permanently removes the user and all related records."""
    user = session.get(User, user_id)
    if user is None:
        raise ValueError(f"No user with id={user_id}.")
    session.delete(user)
    session.flush()
