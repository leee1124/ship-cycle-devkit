from app.api import handle
from tests.support import AppTest


class CouponTest(AppTest):
    def setUp(self):
        super().setUp()
        self.conn.executemany("INSERT INTO coupons (code, kind, value, max_uses, expires_at) VALUES (?, ?, ?, ?, ?)", [
            ("SPRING10", "percent", 10, 2, "2999-01-01T00:00:00Z"), ("FIVEOFF", "fixed", 500, 5, "2999-01-01T00:00:00Z"),
            ("OLDCODE", "percent", 50, 5, "2020-01-01T00:00:00Z")])

    def buy(self, coupon=None):
        return handle(self.conn, "POST /orders", self.ann, {"items": [{"title": "lamp", "qty": 1, "unit_cents": 1999}], "coupon": coupon})

    def test_percentage_and_fixed_amount(self):
        self.assertEqual([self.buy(c)[1]["total_cents"] for c in (None, "spring10", "FIVEOFF")], [1999, 1800, 1499])

    def test_order_names_its_coupon(self):
        self.assertEqual([self.buy(c)[1]["coupon"] for c in (None, " spring10 ")], [None, "SPRING10"])

    def test_limit_and_expiry(self):
        self.assertEqual([self.buy("SPRING10")[0] for _ in range(3)], [200, 200, 400])
        before = self.conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        self.assertEqual([self.buy(c)[0] for c in ("OLDCODE", "NOSUCHCODE", "x' OR 1=1")], [400, 400, 400])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], before)
