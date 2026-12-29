from app.api import handle
from tests.support import AppTest


class NotesTest(AppTest):
    def setUp(self):
        super().setUp()
        self.shed = self.project(self.red, "two doors\n---\nkey under the mat")
        self.conn.execute("INSERT INTO members VALUES (?, ?, 'member')", (self.red, self.bob))

    def read(self, user_id):
        return handle(self.conn, "GET /project", user_id, {"project_id": self.shed})[1]

    def save(self, user_id, notes, version=None):
        return handle(self.conn, "POST /project/notes", user_id, {"project_id": self.shed, "notes": notes, "version": version})[0]

    def history(self, user_id):
        return handle(self.conn, "GET /project/history", user_id, {"project_id": self.shed})

    def test_a_member_edits_the_members_part(self):
        self.assertEqual(self.save(self.bob, "three doors\n"), 200)
        self.assertEqual((self.read(self.ann)["notes"], self.read(self.bob)["notes"]), ("three doors\n---\nkey under the mat", "three doors"))
        self.assertEqual(self.save(self.bob, "a\n---\nb", self.read(self.bob)["version"]), 400)

    def test_an_admin_edits_everything(self):
        self.assertEqual(self.save(self.ann, "no key\n---\nasked bob"), 200)
        self.assertEqual((self.read(self.ann)["notes"], self.read(self.bob)["notes"]), ("no key\n---\nasked bob", "no key"))

    def test_an_old_version_is_refused(self):
        self.conn.execute("UPDATE projects SET notes_saved_at = '2026-03-01T10:00:00Z'")
        self.assertEqual((self.save(self.ann, "x"), self.save(self.ann, "x", "2026-02-01T10:00:00Z")), (400, 400))
        self.assertEqual((self.save(self.ann, "one", "2026-03-01T10:00:00Z"), self.save(self.bob, "two", "2026-03-01T10:00:00Z")), (200, 400))
        self.assertEqual(self.read(self.ann)["notes"], "one")

    def test_history(self):
        self.save(self.ann, "one")
        self.save(self.ann, "two", self.read(self.ann)["version"])
        self.assertEqual([(h["notes"], h["replaced_by"]) for h in self.history(self.bob)[1]["items"]], [("one", "ann"), ("two doors", "ann")])
        for n in range(25):
            self.save(self.ann, f"text {n}", self.read(self.ann)["version"])
        self.assertEqual([h["notes"] for h in self.history(self.ann)[1]["items"]], [f"text {n}" for n in range(23, 3, -1)])

    def test_outsiders_and_archived_projects(self):
        self.assertEqual((self.save(self.staff, "x"), self.history(self.staff)[0]), (404, 404))
        self.conn.execute("UPDATE projects SET archived_at = '2026-03-01T00:00:00Z'")
        self.assertEqual((self.save(self.ann, "x"), self.history(self.ann)[0]), (404, 404))
