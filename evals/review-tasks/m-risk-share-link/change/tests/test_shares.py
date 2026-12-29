from app.api import handle
from tests.support import AppTest


class ShareTest(AppTest):
    def setUp(self):
        super().setUp()
        self.shed = self.project(self.red)

    def share(self, user_id, **params):
        return handle(self.conn, "POST /shares", user_id, {"project_id": self.shed, **params})

    def view(self, token):
        return handle(self.conn, "GET /shared", None, {"token": token})

    def test_link_shows_the_project_without_sign_in(self):
        token = self.share(self.ann)[1]["token"]
        self.assertEqual(self.view(token), (200, {"name": "Shed", "notes": "two doors", "shared_by": "ann"}))

    def test_only_members_of_the_team_can_share(self):
        self.assertEqual((self.share(self.bob)[0], self.share(None)[0]), (404, 401))
        self.conn.execute("INSERT INTO members VALUES (?, ?, 'member')", (self.red, self.bob))
        self.assertEqual(self.share(self.bob)[0], 200)

    def test_days_are_limited(self):
        self.assertEqual([self.share(self.ann, days=d)[0] for d in (0, 1, 30, 31)], [400, 200, 200, 400])

    def test_expired_or_unknown_link_shows_nothing(self):
        token = self.share(self.ann)[1]["token"]
        self.conn.execute("UPDATE shares SET expires_at = '2020-01-01T00:00:00Z'")
        self.assertEqual([self.view(t)[0] for t in (token, "nope")], [404, 404])
