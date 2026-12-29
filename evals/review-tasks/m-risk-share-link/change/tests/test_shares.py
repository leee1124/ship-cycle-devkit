from app.api import handle
from tests.support import AppTest


class ShareTest(AppTest):
    def setUp(self):
        super().setUp()
        self.project = self.conn.execute("INSERT INTO projects (team_id, created_by, name, notes) VALUES (?, ?, 'Shed', 'two doors')",
                                         (self.red, self.ann)).lastrowid

    def share(self, user_id, **params):
        return handle(self.conn, "POST /shares", user_id, {"team_id": self.red, "project_id": self.project, **params})

    def test_link_shows_the_project_without_sign_in(self):
        token = self.share(self.ann)[1]["token"]
        status, body = handle(self.conn, "GET /shared", None, {"token": token})
        self.assertEqual((status, body["name"], body["notes"], body["shared_by"]["name"]), (200, "Shed", "two doors", "ann"))

    def test_only_members_can_share(self):
        self.assertEqual((self.share(self.bob)[0], self.share(None)[0]), (404, 401))

    def test_days_are_limited(self):
        self.assertEqual([self.share(self.ann, days=d)[0] for d in (0, 1, 30, 31)], [400, 200, 200, 400])

    def test_expired_or_unknown_link_shows_nothing(self):
        token = self.share(self.ann)[1]["token"]
        self.conn.execute("UPDATE shares SET expires_at = '2020-01-01T00:00:00Z'")
        self.assertEqual([handle(self.conn, "GET /shared", None, {"token": t})[0] for t in (token, "nope")], [404, 404])
