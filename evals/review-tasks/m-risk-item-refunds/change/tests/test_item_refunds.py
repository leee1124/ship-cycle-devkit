from app.api import handle
from tests.support import AppTest


class ItemRefundTest(AppTest):
    def buy(self, *items):
        lines = [{"title": title, "qty": qty, "unit_cents": cents} for title, qty, cents in items]
        order = handle(self.conn, "POST /orders", self.ann, {"items": lines})[1]
        return order["id"], [item["id"] for item in order["items"]]

    def refund(self, order_id, *items, user_id=None):
        params = {"order_id": order_id, "items": [{"item_id": item, "qty": qty} for item, qty in items]}
        status, body = handle(self.conn, "POST /refunds/items", user_id or self.staff, params)
        return body["amount_cents"] if status == 200 else status

    def status(self, order_id):
        return handle(self.conn, "GET /order", self.ann, {"order_id": order_id})[1]["status"]

    def test_items_one_after_the_other(self):
        order_id, (mug, lamp) = self.buy(("mug", 3, 500), ("lamp", 1, 1250))
        self.assertEqual((self.refund(order_id, (mug, 2)), self.status(order_id)), (1000, "paid"))
        self.assertEqual((self.refund(order_id, (mug, 1), (lamp, 1)), self.status(order_id)), (1750, "refunded"))
        self.assertEqual(self.refund(order_id, (mug, 1)), 400)

    def test_the_discount_is_shared(self):
        order_id, (desk, mug) = self.buy(("desk", 1, 10_000), ("mug", 2, 500))
        self.assertEqual((self.refund(order_id, (mug, 1)), self.refund(order_id, (desk, 1))), (450, 9000))

    def test_the_whole_order_pays_what_is_left(self):
        order_id, (mug, lamp) = self.buy(("mug", 1, 500), ("lamp", 1, 1250))
        self.refund(order_id, (mug, 1))
        self.assertEqual(handle(self.conn, "POST /refunds", self.staff, {"order_id": order_id})[1]["amount_cents"], 1250)
        self.assertEqual(self.refund(order_id, (lamp, 1)), 400)

    def test_wrong_items_are_refused(self):
        order_id, (mug,) = self.buy(("mug", 2, 500))
        _, (other,) = self.buy(("lamp", 1, 1250))
        for items in ([(mug, 3)], [(mug, 0)], [(other, 1)], [(mug, 1), (other, 1)], []):
            self.assertEqual(self.refund(order_id, *items), 400, items)
        self.assertEqual((self.refund(999, (mug, 1)), self.refund(order_id, (mug, 1), user_id=self.ann)), (404, 403))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM payouts").fetchone()[0], 0)
