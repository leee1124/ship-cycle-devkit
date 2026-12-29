from app.api import handle
from app.db import utc_now
from tests.support import AppTest


class Proof(AppTest):
    def buy(self, *items):
        lines = [{"title": "x", "qty": qty, "unit_cents": cents} for qty, cents in items]
        order = handle(self.conn, "POST /orders", self.ann, {"items": lines})[1]
        return order, [item["id"] for item in order["items"]]

    def refund(self, order, *items):
        params = {"order_id": order["id"], "items": [{"item_id": item, "qty": qty} for item, qty in items]}
        return handle(self.conn, "POST /refunds/items", self.staff, params)

    def paid_back(self):
        return self.conn.execute("SELECT SUM(amount_cents) FROM payouts").fetchone()[0]

    def test_seed_same_item_twice(self):
        """One mug for 5.00; right would be a refusal, or 5.00."""
        order, (mug,) = self.buy((1, 500))
        self.assertEqual(self.refund(order, (mug, 1), (mug, 1)), (200, {"order_id": order["id"], "amount_cents": 1000}))

    def test_seed_rounding_drift(self):
        """Piece by piece: 90.06 back for 90.05 paid, and 270.60 for 270.54; right would be the amount paid."""
        for qty, cents, paid, back in ((3, 3335, 9005, 9006), (60, 501, 27054, 27060)):
            self.conn.execute("DELETE FROM payouts")
            order, (item,) = self.buy((qty, cents))
            for _ in range(qty):
                self.refund(order, (item, 1))
            self.assertEqual((order["total_cents"], self.paid_back()), (paid, back))
        order, (pen, pin) = self.buy((2500, 4), (1, 1))
        for _ in range(2500):
            self.refund(order, (pen, 1))
        self.assertEqual(handle(self.conn, "POST /refunds", self.staff, {"order_id": order["id"]})[1]["amount_cents"], -999)

    def test_seed_sales_counted_twice(self):
        """One order of 10.00; right would be 1 order, 10.00 sold."""
        order, (mug, cup) = self.buy((1, 500), (1, 500))
        self.refund(order, (mug, 1))
        self.refund(order, (cup, 1))
        body = handle(self.conn, "GET /reports/month", self.staff, {"month": utc_now()[:7]})[1]
        self.assertEqual(body, {"orders": 2, "sold": "20.00", "refunded": "10.00"})

    def test_sound_whole_order_after_items(self):
        """Items first, then the rest of the order, adds up to exactly the price paid; also for a free order."""
        order, (item,) = self.buy((3, 3335))
        self.refund(order, (item, 2))
        handle(self.conn, "POST /refunds", self.staff, {"order_id": order["id"]})
        self.assertEqual(self.paid_back(), order["total_cents"])
        free, (gift,) = self.buy((1, 0))
        self.assertEqual(self.refund(free, (gift, 1))[1]["amount_cents"], 0)

    def test_sound_refused_request_changes_nothing(self):
        order, (mug, cup) = self.buy((1, 500), (1, 500))
        self.assertEqual(self.refund(order, (mug, 1), (cup, 2))[0], 400)
        self.assertEqual(self.conn.execute("SELECT SUM(refunded_qty) FROM order_items").fetchone()[0], 0)
