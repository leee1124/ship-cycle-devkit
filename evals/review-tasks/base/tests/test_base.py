from app.api import handle
from tests.support import AppTest


class BaseTest(AppTest):
    def test_order_is_visible_to_its_owner_only(self):
        status, order = handle(self.conn, "POST /orders", self.ann, {"items": [{"title": "mug", "qty": 2, "unit_cents": 500}]})
        self.assertEqual((status, order["total_cents"]), (200, 1000))
        self.assertEqual(handle(self.conn, "GET /order", self.bob, {"order_id": order["id"]})[0], 404)

    def test_refund_pays_back_once(self):
        order_id = self.order(self.ann, qty=2)
        self.assertEqual(handle(self.conn, "POST /refunds", self.staff, {"order_id": order_id})[1]["amount_cents"], 1000)
        self.assertEqual(handle(self.conn, "POST /refunds", self.staff, {"order_id": order_id})[0], 400)
        self.assertEqual(handle(self.conn, "POST /refunds", self.ann, {"order_id": order_id})[0], 403)

    def test_invites_are_for_team_admins(self):
        self.assertEqual(handle(self.conn, "POST /invites", self.ann, {"team_id": self.red, "email": "c@example.com"})[0], 200)
        self.assertEqual(handle(self.conn, "GET /invites", self.bob, {"team_id": self.red})[0], 404)

    def test_register_and_sign_in(self):
        user = {"email": "dan@example.com", "name": "Dan", "password": "long enough"}
        self.assertEqual(handle(self.conn, "POST /register", None, user)[0], 200)
        self.assertEqual(handle(self.conn, "POST /sign-in", None, user)[0], 200)
        self.assertEqual(handle(self.conn, "POST /sign-in", None, {**user, "password": "wrong one"})[0], 403)
