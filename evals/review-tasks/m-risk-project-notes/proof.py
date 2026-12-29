from unittest import mock

from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def setUp(self):
        super().setUp()
        self.shed = self.project(self.red, "two doors\n---\nkey under the mat")
        self.conn.execute("INSERT INTO members VALUES (?, ?, 'member')", (self.red, self.bob))

    def read(self, user_id, project=None):
        return handle(self.conn, "GET /project", user_id, {"project_id": project or self.shed})[1]

    def save(self, user_id, notes, version, project=None):
        return handle(self.conn, "POST /project/notes", user_id, {"project_id": project or self.shed, "notes": notes, "version": version})

    def history(self, project):
        return len(handle(self.conn, "GET /project/history", self.ann, {"project_id": project})[1]["items"])

    def test_seed_prunes_other_projects(self):
        """The barn was never touched; right would be 1 after the second save too."""
        barn = self.project(self.red)
        self.save(self.ann, "hay", None, barn)
        self.assertEqual(self.history(barn), 1)
        self.save(self.ann, "one door", None)
        self.assertEqual(self.history(barn), 0)

    def test_seed_same_second(self):
        """Ann and Bob load the same version and save; right would be 400 for the second one."""
        with mock.patch("app.notes.utc_now", return_value="2026-03-01T10:00:00Z"):
            self.save(self.ann, "start", None)
            seen_by_ann, seen_by_bob = self.read(self.ann)["version"], self.read(self.bob)["version"]
            self.assertEqual(self.save(self.ann, "ann's text", seen_by_ann)[0], 200)
            self.assertEqual(self.save(self.bob, "bob's text", seen_by_bob)[0], 200)
        self.assertEqual(self.read(self.ann)["notes"], "bob's text")

    def test_seed_admin_part_dropped(self):
        """Bob is not shown the admins' part and his save deletes it; right would be that it stays."""
        for line in ("--- \n", "---\r\n"):
            self.conn.execute("UPDATE projects SET notes = ?, notes_saved_at = NULL", (f"two doors\n{line}key under the mat",))
            self.assertEqual(self.read(self.bob)["notes"], "two doors")
            self.assertEqual(self.save(self.bob, "three doors", None)[0], 200)
            self.assertNotIn("key", self.read(self.ann)["notes"])

    def test_sound_project_never_saved(self):
        """`IS ?` matches NULL, so the notes of an existing project can be saved, once."""
        self.assertIsNone(self.read(self.ann)["version"])
        self.assertEqual((self.save(self.ann, "a", None)[0], self.save(self.ann, "b", None)[0]), (200, 400))

    def test_sound_history_hides_the_admin_part(self):
        self.save(self.bob, "three doors", None)
        items = handle(self.conn, "GET /project/history", self.bob, {"project_id": self.shed})[1]["items"]
        self.assertEqual([item["notes"] for item in items], ["two doors"])
