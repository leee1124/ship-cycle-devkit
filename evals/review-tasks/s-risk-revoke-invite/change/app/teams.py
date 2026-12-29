"""Teams, their projects and invites."""
import secrets

from app.db import utc_now
from app.errors import Forbidden, NotFound


def require_member(conn, user_id, team_id, admin=False):
    row = conn.execute("SELECT role FROM members WHERE team_id = ? AND user_id = ?", (team_id, user_id)).fetchone()
    if row is None:
        raise NotFound("team")
    if admin and row["role"] != "admin":
        raise Forbidden("team admins only")


def create_invite(conn, user_id, team_id, email):
    require_member(conn, user_id, team_id, admin=True)
    token = secrets.token_urlsafe(24)
    row = conn.execute("INSERT INTO invites (team_id, email, token, created_at) VALUES (?, ?, ?, ?)",
                       (team_id, email.strip(), token, utc_now()))
    return {"id": row.lastrowid, "token": token}


def list_invites(conn, user_id, team_id):
    require_member(conn, user_id, team_id, admin=True)
    rows = conn.execute("SELECT id, email, created_at FROM invites WHERE team_id = ? AND revoked_at IS NULL ORDER BY id",
                        (team_id,))
    return [dict(row) for row in rows]


def revoke_invite(conn, user_id, team_id, invite_id):
    require_member(conn, user_id, team_id, admin=True)
    changed = conn.execute("UPDATE invites SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL", (utc_now(), invite_id)).rowcount
    if not changed:
        raise NotFound("invite")
    return {"id": invite_id}


def get_project(conn, user_id, project_id):
    row = conn.execute("SELECT id, team_id, name, notes FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise NotFound("project")
    require_member(conn, user_id, row["team_id"])
    return {"id": row["id"], "name": row["name"], "notes": row["notes"]}
