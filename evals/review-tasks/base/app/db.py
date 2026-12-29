"""Database access: connect, migrate, and one transaction per service call."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def connect(path=":memory:"):
    conn = sqlite3.connect(path, isolation_level=None, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS applied (name TEXT PRIMARY KEY)")
    done = {row["name"] for row in conn.execute("SELECT name FROM applied")}
    for script in sorted(MIGRATIONS.glob("*.sql")):
        if script.name not in done:
            _run_script(conn, script)


def _run_script(conn, script):
    """The whole script and its mark in `applied`, or nothing."""
    sql = script.read_text(encoding="utf-8")
    try:
        conn.executescript(f"BEGIN;\n{sql}\nINSERT INTO applied (name) VALUES ('{script.name}');\nCOMMIT;")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


@contextmanager
def transaction(conn):
    """BEGIN (deferred), then COMMIT, or ROLLBACK when the block raises."""
    conn.execute("BEGIN")
    try:
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
