from app.api import handle
from tests.support import AppTest


class RemoveMemberTest(AppTest):
    def setUp(self):
        super().setUp()
        self.shed = self.project(self.red)
        self.conn.execute("INSERT INTO members VALUES (?, ?, 'member')", (self.red, self.bob))

    def remove(self, user_id, member_id):
        return handle(self.conn, "POST /members/remove", user_id, {"team_id": self.red, "user_id": member_id})[0]

    def test_a_removed_member_no_longer_sees_the_project(self):
        self.assertEqual(handle(self.conn, "GET /project", self.bob, {"project_id": self.shed})[0], 200)
        self.assertEqual(self.remove(self.ann, self.bob), 200)
        self.assertEqual(handle(self.conn, "GET /project", self.bob, {"project_id": self.shed})[0], 404)
        self.assertEqual(self.remove(self.ann, self.bob), 404)

    def test_other_teams_are_untouched(self):
        self.remove(self.ann, self.bob)
        self.assertEqual(handle(self.conn, "GET /invites", self.bob, {"team_id": self.blue})[0], 200)

    def test_only_admins_of_the_team(self):
        self.assertEqual((self.remove(self.bob, self.ann), self.remove(self.staff, self.bob)), (403, 404))

    def test_the_last_admin_stays(self):
        self.assertEqual(self.remove(self.ann, self.ann), 400)
        self.conn.execute("UPDATE members SET role = 'admin' WHERE team_id = ? AND user_id = ?", (self.red, self.bob))
        self.assertEqual((self.remove(self.ann, self.ann), self.remove(self.bob, self.bob)), (200, 400))
