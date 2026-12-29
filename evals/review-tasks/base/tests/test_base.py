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

    def test_large_orders_are_discounted_and_refunded_at_the_price_paid(self):
        items = [{"title": "desk", "qty": 1, "unit_cents": 10_000}, {"title": "mug", "qty": 1, "unit_cents": 500}]
        order = handle(self.conn, "POST /orders", self.ann, {"items": items})[1]
        self.assertEqual((order["total_cents"], [i["title"] for i in order["items"]]), (9450, ["desk", "mug"]))
        self.assertEqual(handle(self.conn, "POST /refunds", self.staff, {"order_id": order["id"]})[1]["amount_cents"], 9450)

    def test_catalogue(self):
        product = {"title": "lamp", "unit_cents": 1250}
        self.assertEqual(handle(self.conn, "POST /products", self.ann, product)[0], 403)
        lamp = handle(self.conn, "POST /products", self.staff, product)[1]["id"]
        self.assertEqual([p["title"] for p in handle(self.conn, "GET /products", self.ann)[1]["items"]], ["lamp"])
        for product_id, unit_cents, status in ((lamp, 1250, 200), (lamp, 1, 400), (lamp + 1, 1250, 400)):
            items = [{"title": "lamp", "qty": 1, "unit_cents": unit_cents, "product_id": product_id}]
            self.assertEqual(handle(self.conn, "POST /orders", self.ann, {"items": items})[0], status)

    def test_monthly_figures(self):
        self.order(self.ann, "2026-03-31T23:59:59Z", unit_cents=1250)
        self.order(self.ann, "2026-04-01T00:00:00Z")
        handle(self.conn, "POST /refunds", self.staff, {"order_id": 1})
        self.assertEqual(handle(self.conn, "GET /reports/month", self.staff, {"month": "2026-03"})[1],
                         {"orders": 1, "sold": "12.50", "refunded": "12.50"})
        self.assertEqual(handle(self.conn, "GET /reports/month", self.ann, {"month": "2026-03"})[0], 403)
        self.assertEqual(handle(self.conn, "GET /statement", self.ann, {"month": "2026-03"})[1],
                         {"lines": [{"date": "2026-03-31", "text": "Order 1", "amount": "12.50"}], "total": "12.50"})

    def test_invite_is_accepted_by_its_address_only(self):
        token = handle(self.conn, "POST /invites", self.ann, {"team_id": self.red, "email": "bob@example.com"})[1]["token"]
        self.assertEqual(handle(self.conn, "POST /invites/accept", self.staff, {"token": token})[0], 404)
        self.assertEqual(handle(self.conn, "POST /invites/accept", self.bob, {"token": token})[1], {"team_id": self.red})

    def test_project_notes(self):
        project = self.project(self.red, "two doors\n---\nkey under the mat")
        self.conn.execute("INSERT INTO members VALUES (?, ?, 'member')", (self.red, self.bob))
        notes = [handle(self.conn, "GET /project", u, {"project_id": project})[1]["notes"] for u in (self.ann, self.bob)]
        self.assertEqual(notes, ["two doors\n---\nkey under the mat", "two doors"])
        self.conn.execute("UPDATE projects SET archived_at = '2026-03-01T00:00:00Z'")
        self.assertEqual(handle(self.conn, "GET /project", self.ann, {"project_id": project})[0], 404)
