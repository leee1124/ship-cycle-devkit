"""Teams, their projects and invites."""
import secrets
from itertools import takewhile

from app.db import transaction, utc_now
from app.errors import Forbidden, Invalid, NotFound


def require_member(conn, user_id, team_id, admin=False):
    row = conn.execute("SELECT role FROM members WHERE team_id = ? AND user_id = ?", (team_id, user_id)).fetchone()
    if row is None:
        raise NotFound("team")
    if admin and row["role"] != "admin":
        raise Forbidden("team admins only")
    return row["role"]


def remove_member(conn, user_id, team_id, member_id):
    with transaction(conn):
        require_member(conn, user_id, team_id, admin=True)
        require_member(conn, member_id, team_id)
        conn.execute("DELETE FROM members WHERE team_id = ? AND user_id = ?", (team_id, member_id))
        if conn.execute("SELECT 1 FROM members WHERE team_id = ? AND role = 'admin'", (team_id,)).fetchone() is None:
            raise Invalid("a team needs an admin")
    return {"user_id": member_id}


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


def accept_invite(conn, user_id, token):
    """Joins the team; the link works for the invited address only."""
    invite = conn.execute("SELECT i.team_id FROM invites i JOIN users u ON u.email = i.email "
                          "WHERE i.token = ? AND u.id = ? AND i.revoked_at IS NULL", (token, user_id)).fetchone()
    if invite is None:
        raise NotFound("invite")
    conn.execute("INSERT OR IGNORE INTO members (team_id, user_id, role) VALUES (?, ?, 'member')", (invite["team_id"], user_id))
    return {"team_id": invite["team_id"]}


def _notes_for(role, notes):
    """Text below a line `---` is for the team's admins."""
    return notes if role == "admin" else "\n".join(takewhile(lambda line: line.strip() != "---", notes.splitlines()))


def get_project(conn, user_id, project_id):
    row = conn.execute("SELECT id, team_id, name, notes FROM projects WHERE id = ? AND archived_at IS NULL", (project_id,)).fetchone()
    if row is None:
        raise NotFound("project")
    role = require_member(conn, user_id, row["team_id"])
    return {"id": row["id"], "name": row["name"], "notes": _notes_for(role, row["notes"])}
