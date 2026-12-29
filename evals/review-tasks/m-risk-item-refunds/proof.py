from itertools import count

from app import db
from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def setUp(self):
        super().setUp()
        self.numbers = count(1)

    def buy(self, *items):
        lines = [{"title": "x", "qty": qty, "unit_cents": cents} for qty, cents in items]
        order = handle(self.conn, "POST /orders", self.ann, {"items": lines})[1]
        return order, [item["id"] for item in order["items"]]

    def refund(self, order, *items, request_id=None):
        params = {"order_id": order["id"], "request_id": request_id or f"r{next(self.numbers)}",
                  "items": [{"item_id": item, "qty": qty} for item, qty in items]}
        return handle(self.conn, "POST /refunds/items", self.staff, params)

    def paid_back(self, order):
        return self.conn.execute("SELECT COALESCE(SUM(amount_cents), 0) FROM payouts WHERE order_id = ?", (order["id"],)).fetchone()[0]

    def test_seed_sales_counted_twice(self):
        """One order of 10.00; right would be 1 order, 10.00 sold."""
        order, (mug, cup) = self.buy((1, 500), (1, 500))
        self.refund(order, (mug, 1))
        self.refund(order, (cup, 1))
        self.conn.execute("UPDATE orders SET created_at = '2026-03-10T09:00:00Z'")
        body = handle(self.conn, "GET /reports/month", self.staff, {"month": "2026-03"})[1]
        self.assertEqual(body, {"orders": 2, "sold": "20.00", "refunded": "10.00"})

    def test_seed_cents_left_over(self):
        """Everything is refunded, in one request or several; right would be the total paid each time."""
        for prices, paid, back in (((3335, 6667), 9002, 9001), ((3333, 3334, 3335), 9002, 9000)):
            for together in (True, False):
                order, ids = self.buy(*((1, cents) for cents in prices))
                for part in ([[(i, 1) for i in ids]] if together else [[(i, 1)] for i in ids]):
                    self.assertEqual(self.refund(order, *part)[0], 200)
                self.assertEqual((order["total_cents"], self.paid_back(order)), (paid, back))
                self.assertEqual(handle(self.conn, "POST /refunds", self.staff, {"order_id": order["id"]})[0], 400)

    def test_seed_legacy_refundable(self):
        """An order refunded before the migration; right would be `refundable` 0."""
        old = db.connect()
        self.addCleanup(old.close)
        old.execute("CREATE TABLE applied (name TEXT PRIMARY KEY)")
        for script in sorted(db.MIGRATIONS.glob("00[123]_*.sql")):
            old.executescript(script.read_text(encoding="utf-8"))
            old.execute("INSERT INTO applied VALUES (?)", (script.name,))
        old.executescript("INSERT INTO users (id, email, name, password_hash) VALUES (1, 'a@x', 'a', 'x');"
                          "INSERT INTO orders VALUES (1, 1, 'refunded', 500, '2026-01-01T00:00:00Z');"
                          "INSERT INTO order_items (order_id, title, qty, unit_cents) VALUES (1, 'mug', 1, 500);"
                          "INSERT INTO payouts VALUES (1, 1, 500, '2026-01-02T00:00:00Z');")
        db.migrate(old)
        order = handle(old, "GET /order", 1, {"order_id": 1})[1]
        self.assertEqual((order["status"], order["items"][0]["refundable"]), ("refunded", 1))

    def test_seed_request_of_another_order(self):
        """Two orders, one id; right would be a refusal, or 12.50 for the second order."""
        (first, (mug,)), (second, (lamp,)) = self.buy((1, 500)), self.buy((1, 1250))
        self.refund(first, (mug, 1), request_id="a")
        self.assertEqual(self.refund(second, (lamp, 1), request_id="a"), (200, {"order_id": first["id"], "amount_cents": 500}))
        self.assertEqual(self.paid_back(second), 0)

    def test_sound_pieces_of_one_item(self):
        """Within one item the rounding never drifts, whatever the steps."""
        for qty, cents in ((3, 3335), (60, 501), (2501, 4)):
            order, (item,) = self.buy((qty, cents))
            for _ in range(qty):
                self.refund(order, (item, 1))
            self.assertEqual(self.paid_back(order), order["total_cents"])

    def test_sound_whole_order_after_items(self):
        order, (one, two) = self.buy((1, 3335), (1, 6667))
        self.refund(order, (one, 1))
        rest = handle(self.conn, "POST /refunds", self.staff, {"order_id": order["id"]})[1]["amount_cents"]
        self.assertGreater(rest, 0)
        self.assertEqual(self.paid_back(order), order["total_cents"])

    def test_sound_one_item_named_twice(self):
        order, (mug,) = self.buy((1, 500))
        self.assertEqual(self.refund(order, (mug, 1), (mug, 1))[0], 400)
        self.assertEqual(self.paid_back(order), 0)
        self.assertEqual(handle(self.conn, "GET /order", self.ann, {"order_id": order["id"]})[1]["items"][0]["refundable"], 1)
