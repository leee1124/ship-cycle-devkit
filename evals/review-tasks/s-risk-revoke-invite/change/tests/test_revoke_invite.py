from app.api import handle
from tests.support import AppTest


class RevokeInviteTest(AppTest):
    def setUp(self):
        super().setUp()
        self.invite = handle(self.conn, "POST /invites", self.ann, {"team_id": self.red, "email": "c@example.com"})[1]["id"]

    def revoke(self, user_id):
        return handle(self.conn, "POST /invites/revoke", user_id, {"team_id": self.red, "invite_id": self.invite})[0]

    def test_admin_revokes_once(self):
        self.assertEqual((self.revoke(self.ann), self.revoke(self.ann)), (200, 404))
        self.assertEqual(handle(self.conn, "GET /invites", self.ann, {"team_id": self.red})[1], [])

    def test_others_cannot(self):
        self.conn.execute("INSERT INTO members VALUES (?, ?, 'member')", (self.red, self.bob))
        self.assertEqual((self.revoke(self.bob), self.revoke(self.staff)), (403, 404))
