from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def setUp(self):
        super().setUp()
        self.shed = self.project(self.red, "two doors\n---\nkey under the mat")
        self.conn.execute("INSERT INTO members VALUES (?, ?, 'member')", (self.red, self.bob))

    def share(self):
        return handle(self.conn, "POST /shares", self.bob, {"project_id": self.shed})

    def view(self, token):
        return handle(self.conn, "GET /shared", None, {"token": token})

    def test_seed_admin_notes_public(self):
        """The member who shares cannot see the admins' part; right would be `two doors` for everyone else too."""
        self.assertEqual(handle(self.conn, "GET /project", self.bob, {"project_id": self.shed})[1]["notes"], "two doors")
        self.assertIn("key under the mat", self.view(self.share()[1]["token"])[1]["notes"])

    def test_seed_archived_still_public(self):
        """Not even an admin can open the project any more; right would be 404 for the link too."""
        token = self.share()[1]["token"]
        self.conn.execute("UPDATE projects SET archived_at = '2026-03-01T00:00:00Z'")
        self.assertEqual(handle(self.conn, "GET /project", self.ann, {"project_id": self.shed})[0], 404)
        self.assertEqual(self.view(token)[0], 200)

    def test_sound_no_new_link_for_an_archived_project(self):
        self.conn.execute("UPDATE projects SET archived_at = '2026-03-01T00:00:00Z'")
        self.assertEqual(self.share()[0], 404)
