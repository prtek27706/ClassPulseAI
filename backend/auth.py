"""
auth.py – Authentication helpers.

Responsibilities
----------------
* Hash passwords with bcrypt
* Verify passwords
* Register new users (teacher or student)
* Login (returns the authenticated User or raises)
"""

from __future__ import annotations

import re

import bcrypt
from sqlalchemy.orm import Session

from backend.models import User, Role

# ---------------------------------------------------------------------------
# Password utilities
# ---------------------------------------------------------------------------

_BCRYPT_ROUNDS = 12          # work factor; increase for stronger hashing
_MIN_PASSWORD_LENGTH = 8


def hash_password(plain: str) -> str:
    """Return a bcrypt hash string for *plain*."""
    if len(plain) < _MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be at least {_MIN_PASSWORD_LENGTH} characters long."
        )
    salt = bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)
    return bcrypt.hashpw(plain.encode(), salt).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """Return True if *plain* matches *hashed*."""
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_\-]{3,80}$")


def _validate_email(email: str) -> None:
    if not _EMAIL_RE.match(email):
        raise ValueError(f"Invalid e-mail address: {email!r}")


def _validate_username(username: str) -> None:
    if not _USERNAME_RE.match(username):
        raise ValueError(
            f"Username {username!r} must be 3–80 characters and contain only "
            "letters, digits, underscores, or hyphens."
        )


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register_user(
    session: Session,
    *,
    username: str,
    email: str,
    password: str,
    full_name: str,
    role: Role | str,
) -> User:
    """
    Create and persist a new user account.

    Parameters
    ----------
    session   : active SQLAlchemy session
    username  : unique login handle
    email     : unique e-mail address
    password  : plain-text password (will be hashed)
    full_name : display name
    role      : ``Role.teacher`` or ``Role.student`` (or the string equivalents)

    Returns
    -------
    The newly created :class:`User` instance.

    Raises
    ------
    ValueError   – validation failure
    RuntimeError – duplicate username or email
    """
    _validate_username(username)
    _validate_email(email)

    if isinstance(role, str):
        try:
            role = Role(role)
        except ValueError:
            raise ValueError(f"Role must be 'teacher' or 'student', got {role!r}.")

    # Uniqueness checks
    if session.query(User).filter_by(username=username).first():
        raise RuntimeError(f"Username {username!r} is already taken.")
    if session.query(User).filter_by(email=email).first():
        raise RuntimeError(f"E-mail {email!r} is already registered.")

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        role=role,
    )
    session.add(user)
    session.flush()   # populate user.id without committing
    return user


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

def login(
    session: Session,
    *,
    username: str,
    password: str,
) -> User:
    """
    Authenticate a user by username + password.

    Returns
    -------
    The matching :class:`User`.

    Raises
    ------
    ValueError – wrong credentials or inactive account
    """
    user: User | None = session.query(User).filter_by(username=username).first()
    if user is None or not verify_password(password, user.password_hash):
        raise ValueError("Invalid username or password.")
    if not user.is_active:
        raise ValueError("This account has been deactivated.")
    return user


# ---------------------------------------------------------------------------
# Password change
# ---------------------------------------------------------------------------

def change_password(
    session: Session,
    *,
    user_id: int,
    current_password: str,
    new_password: str,
) -> None:
    """
    Update a user's password after verifying their current one.

    Raises
    ------
    ValueError – if *current_password* is wrong or *new_password* is invalid
    """
    user: User | None = session.get(User, user_id)
    if user is None:
        raise ValueError(f"No user with id={user_id}.")
    if not verify_password(current_password, user.password_hash):
        raise ValueError("Current password is incorrect.")
    user.password_hash = hash_password(new_password)
    session.flush()
