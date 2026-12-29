"""Public links to a project."""
import secrets
from datetime import datetime, timedelta

from app.db import utc_now
from app.errors import Invalid, NotFound
from app.teams import require_member

MAX_DAYS = 30


def _expiry(days):
    if not 1 <= days <= MAX_DAYS:
        raise Invalid("a link works for 1 to 30 days")
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_share(conn, user_id, team_id, project_id, days):
    require_member(conn, user_id, team_id)
    if conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
        raise NotFound("project")
    token, expires_at = secrets.token_urlsafe(24), _expiry(days)
    conn.execute("INSERT INTO shares (token, project_id, created_by, expires_at) VALUES (?, ?, ?, ?)",
                 (token, project_id, user_id, expires_at))
    return {"token": token, "expires_at": expires_at}


def _shared_by(conn, user_id):
    return dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def view_share(conn, token):
    share = conn.execute("SELECT project_id, created_by FROM shares WHERE token = ? AND expires_at > ?", (token, utc_now())).fetchone()
    if share is None:
        raise NotFound("link")
    project = conn.execute("SELECT name, notes FROM projects WHERE id = ?", (share["project_id"],)).fetchone()
    return {"name": project["name"], "notes": project["notes"], "shared_by": _shared_by(conn, share["created_by"])}
