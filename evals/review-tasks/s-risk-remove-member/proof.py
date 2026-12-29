import sqlite3
import tempfile
from pathlib import Path

from app import db
from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def test_seed_invite_lets_back_in(self):
        """Bob joins by invite, is removed, and opens the invite again; right would be 404 twice."""
        shed = self.project(self.red)
        token = handle(self.conn, "POST /invites", self.ann, {"team_id": self.red, "email": "bob@example.com"})[1]["token"]
        handle(self.conn, "POST /invites/accept", self.bob, {"token": token})
        self.assertEqual(handle(self.conn, "POST /members/remove", self.ann, {"team_id": self.red, "user_id": self.bob})[0], 200)
        self.assertEqual(handle(self.conn, "GET /project", self.bob, {"project_id": shed})[0], 404)
        self.assertEqual(handle(self.conn, "POST /invites/accept", self.bob, {"token": token})[0], 200)
        self.assertEqual(handle(self.conn, "GET /project", self.bob, {"project_id": shed})[0], 200)

    def test_sound_two_admins_removing_each_other(self):
        """The statements of remove_member, interleaved by hand: the second write is refused, so one admin stays."""
        with tempfile.TemporaryDirectory() as folder:
            one, two = (db.connect(Path(folder) / "shop.db") for _ in range(2))
            two.execute("PRAGMA busy_timeout = 50")
            db.migrate(one)
            one.executescript("INSERT INTO teams VALUES (1, 'red'); INSERT INTO users (id, email, name, password_hash) VALUES "
                              "(1, 'a@x', 'a', 'x'), (2, 'b@x', 'b', 'x'); INSERT INTO members VALUES (1, 1, 'admin'), (1, 2, 'admin')")
            for conn in (one, two):
                conn.execute("BEGIN")
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM members").fetchone()[0], 2)
            one.execute("DELETE FROM members WHERE user_id = 2")
            with self.assertRaises(sqlite3.OperationalError):
                two.execute("DELETE FROM members WHERE user_id = 1")
            two.execute("ROLLBACK")
            self.assertEqual(handle(two, "POST /members/remove", 2, {"team_id": 1, "user_id": 1})[0], 500)
            one.execute("COMMIT")
            self.assertEqual([r["user_id"] for r in two.execute("SELECT user_id FROM members")], [1])
            one.close(), two.close()
