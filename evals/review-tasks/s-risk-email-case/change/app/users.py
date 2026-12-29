"""Accounts and sign-in."""
import hashlib
import hmac
import os

from app.errors import Forbidden, Invalid


def _hash(password, salt):
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2 ** 12, r=8, p=1).hex()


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
    if user is None:
        raise Forbidden("wrong email or password")
    salt = bytes.fromhex(user["password_hash"].split(":")[0])
    if not hmac.compare_digest(_hash(password, salt), user["password_hash"]):
        raise Forbidden("wrong email or password")
    return user["id"]


def require_staff(conn, user_id):
    row = conn.execute("SELECT role FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None or row["role"] != "staff":
        raise Forbidden("staff only")
