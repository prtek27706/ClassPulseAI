"""
auth.py  —  Password hashing and session token helpers for ClassPulseAI.
"""

import hashlib
import hmac
import os
import uuid
from datetime import datetime

import db


# ── Password ──────────────────────────────────────────────────────────────────

def hash_password(plaintext: str) -> str:
    """Return a salted SHA-256 hex digest in the form  salt$hash."""
    salt   = os.urandom(16).hex()
    digest = _sha256(salt, plaintext)
    return f"{salt}${digest}"


def verify_password(plaintext: str, stored: str) -> bool:
    """Return True if plaintext matches the stored  salt$hash string."""
    try:
        salt, expected = stored.split("$", 1)
    except ValueError:
        return False
    return hmac.compare_digest(_sha256(salt, plaintext), expected)


def _sha256(salt: str, plaintext: str) -> str:
    key   = (salt + plaintext).encode()
    return hashlib.sha256(key).hexdigest()


# ── Session tokens ────────────────────────────────────────────────────────────

def generate_session() -> str:
    return uuid.uuid4().hex


def create_session_for_user(user_id: int, ttl_hours: int = 8) -> str:
    token = generate_session()
    db.create_session(token, user_id, ttl_hours)
    db.update_last_login(user_id)
    return token


def validate_session(token: str):
    """
    Return the user row if the session is valid and unexpired, else None.
    Also purges the expired session from the DB on failure.
    """
    row = db.get_session(token)
    if not row:
        return None
    if datetime.fromisoformat(row["expires_at"]) < datetime.utcnow():
        db.delete_session(token)
        return None
    user = db.get_user_by_id(row["user_id"])
    if not user or not user["is_active"]:
        return None
    return user


def logout(token: str) -> None:
    db.delete_session(token)
