"""Editing the notes of a project, with their history."""
import re

from app.db import transaction, utc_now
from app.errors import Invalid, NotFound
from app.teams import notes_for, require_member

KEPT = 20
MAX_LENGTH = 20_000
ADMIN_PART = re.compile(r"^---$", re.MULTILINE)


def _open(conn, user_id, project_id):
    row = conn.execute("SELECT team_id, notes, notes_saved_at FROM projects WHERE id = ? AND archived_at IS NULL", (project_id,)).fetchone()
    if row is None:
        raise NotFound("project")
    return row, require_member(conn, user_id, row["team_id"])


def _merged(role, stored, notes):
    """An admin replaces everything; from a member the admins' part is kept."""
    if role == "admin":
        return notes
    if ADMIN_PART.search(notes):
        raise Invalid("a line `---` is reserved")
    admins = ADMIN_PART.search(stored)
    return notes.rstrip("\n") + "\n" + stored[admins.start():] if admins else notes


def save_notes(conn, user_id, project_id, notes, version):
    if not isinstance(notes, str) or len(notes) > MAX_LENGTH:
        raise Invalid("notes not acceptable")
    now = utc_now()
    with transaction(conn):
        project, role = _open(conn, user_id, project_id)
        saved = conn.execute("UPDATE projects SET notes = ?, notes_saved_at = ? WHERE id = ? AND notes_saved_at IS ?",
                             (_merged(role, project["notes"], notes), now, project_id, version)).rowcount
        if not saved:
            raise Invalid("the notes were changed by somebody else")
        conn.execute("INSERT INTO note_history (project_id, notes, replaced_by, replaced_at) VALUES (?, ?, ?, ?)",
                     (project_id, project["notes"], user_id, now))
        conn.execute("DELETE FROM note_history WHERE id NOT IN "
                     "(SELECT id FROM note_history WHERE project_id = ? ORDER BY id DESC LIMIT ?)", (project_id, KEPT))
    return {"version": now}


def history(conn, user_id, project_id):
    _, role = _open(conn, user_id, project_id)
    rows = conn.execute("SELECT h.notes, h.replaced_at, u.name FROM note_history h JOIN users u ON u.id = h.replaced_by "
                        "WHERE h.project_id = ? ORDER BY h.id DESC", (project_id,))
    return [{"notes": notes_for(role, row["notes"]), "replaced_at": row["replaced_at"], "replaced_by": row["name"]} for row in rows]
