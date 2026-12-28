"""Local password and opaque-session authentication. No external identity provider."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import uuid
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field

from .db import Database, utc_now

SESSION_DAYS = 7
COOKIE = "brand_session"
_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_DUMMY = hashlib.scrypt(b"invalid-password", salt=b"0123456789abcdef", n=2**14, r=8, p=1).hex()


class RegisterBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=128)


class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class ProfileBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(min_length=1, max_length=100)


class PasswordBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)


def normalize_email(email: str) -> str:
    value = email.strip().lower()
    if not _EMAIL.fullmatch(value):
        raise ValueError("Enter a valid email address.")
    return value


def password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt$16384$8$1${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, n, r, p, salt, digest = encoded.split("$")
        if algorithm != "scrypt" or (n, r, p) != ("16384", "8", "1"):
            return False
        actual = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except (ValueError, OverflowError):
        return False


def _public(row: sqlite3.Row) -> dict:
    return {key: row[key] for key in ("id", "email", "display_name", "created_at")}


class AuthStore:
    def __init__(self, db: Database):
        self.db = db

    def register(self, email: str, display_name: str, password: str) -> dict:
        email = normalize_email(email)
        display_name = display_name.strip()
        if not display_name or len(password.encode("utf-8")) > 1024:
            raise ValueError("Invalid name or password.")
        user_id, now = uuid.uuid4().hex, utc_now()
        with self.db.transaction() as conn:
            conn.execute("INSERT INTO users (id, email, display_name, password_hash, created_at, updated_at) "
                         "VALUES (?, ?, ?, ?, ?, ?)", (user_id, email, display_name, password_hash(password), now, now))
            return _public(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    def authenticate(self, email: str, password: str) -> dict | None:
        try:
            email = normalize_email(email)
        except ValueError:
            email = ""
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row:
            verify_password(password, f"scrypt$16384$8$1$0123456789abcdef${_DUMMY}")
            return None
        return _public(row) if verify_password(password, row["password_hash"]) else None

    def create_session(self, user_id: str) -> tuple[str, str]:
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        expires = (datetime.now(UTC) + timedelta(days=SESSION_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.db.transaction() as conn:
            conn.execute("INSERT INTO sessions VALUES (?, ?, ?, ?, ?, NULL)",
                         (hashlib.sha256(token.encode()).hexdigest(), user_id, csrf, utc_now(), expires))
        return token, csrf

    def session(self, token: str | None) -> dict | None:
        if not token or len(token) > 100:
            return None
        with self.db.connect() as conn:
            row = conn.execute("SELECT s.csrf_token, s.expires_at, s.revoked_at, u.id, u.email, u.display_name, u.created_at "
                               "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
                               (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if not row or row["revoked_at"] or row["expires_at"] <= utc_now():
            return None
        return {"user": _public(row), "csrf_token": row["csrf_token"], "expires_at": row["expires_at"]}

    def revoke(self, token: str | None) -> None:
        if not token:
            return
        with self.db.transaction() as conn:
            conn.execute("UPDATE sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL",
                         (utc_now(), hashlib.sha256(token.encode()).hexdigest()))

    def profile(self, user_id: str, display_name: str) -> dict:
        display_name = display_name.strip()
        if not display_name:
            raise ValueError("Display name is required.")
        with self.db.transaction() as conn:
            conn.execute("UPDATE users SET display_name = ?, updated_at = ? WHERE id = ?", (display_name, utc_now(), user_id))
            return _public(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    def change_password(self, user_id: str, old: str, new: str) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row or not verify_password(old, row[0]) or len(new.encode("utf-8")) > 1024:
                return False
            conn.execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                         (password_hash(new), utc_now(), user_id))
            conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (utc_now(), user_id))
            return True
