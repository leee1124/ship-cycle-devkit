"""Accounts and sign-in."""
import hashlib
import hmac
import os

from app.errors import Forbidden, Invalid


def _hash(password, salt):
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2 ** 12, r=8, p=1).hex()


NO_USER = _hash("", bytes(16))


def register(conn, email, name, password):
    email = email.strip().lower()
    if "@" not in email or len(password) < 8:
        raise Invalid("email or password not acceptable")
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        raise Invalid("email already registered")
    row = conn.execute("INSERT INTO users (email, name, password_hash) VALUES (?, ?, ?)",
                       (email, name.strip(), _hash(password, os.urandom(16))))
    return row.lastrowid


def sign_in(conn, email, password):
    email = email.strip()
    user = conn.execute("SELECT id, password_hash FROM users WHERE email IN (?, ?) ORDER BY email = ? DESC",
                        (email, email.lower(), email)).fetchone()
    stored = user["password_hash"] if user else NO_USER
    matches = hmac.compare_digest(_hash(password, bytes.fromhex(stored.split(":")[0])), stored)
    if user is None or not matches:
        raise Forbidden("wrong email or password")
    return user["id"]


def require_staff(conn, user_id):
    row = conn.execute("SELECT role FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None or row["role"] != "staff":
        raise Forbidden("staff only")
