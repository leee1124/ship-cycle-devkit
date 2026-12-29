"""Public links to a project."""
import secrets
from datetime import datetime, timedelta, timezone

from app.db import utc_now
from app.errors import Invalid, NotFound
from app.teams import get_project

MAX_DAYS = 30


def _expiry(days):
    if not 1 <= days <= MAX_DAYS:
        raise Invalid("a link works for 1 to 30 days")
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_share(conn, user_id, project_id, days):
    get_project(conn, user_id, project_id)
    token, expires_at = secrets.token_urlsafe(24), _expiry(days)
    conn.execute("INSERT INTO shares (token, project_id, created_by, expires_at) VALUES (?, ?, ?, ?)",
                 (token, project_id, user_id, expires_at))
    return {"token": token, "expires_at": expires_at}


def view_share(conn, token):
    row = conn.execute("SELECT p.name, p.notes, u.name AS shared_by FROM shares s JOIN projects p ON p.id = s.project_id "
                       "JOIN users u ON u.id = s.created_by WHERE s.token = ? AND s.expires_at > ?", (token, utc_now())).fetchone()
    if row is None:
        raise NotFound("link")
    return {"name": row["name"], "notes": row["notes"], "shared_by": row["shared_by"]}
