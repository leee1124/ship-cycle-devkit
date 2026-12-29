from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def setUp(self):
        super().setUp()
        self.desk, self.mug = (handle(self.conn, "POST /products", self.staff, {"title": t, "unit_cents": c})[1]["id"]
                               for t, c in (("desk", 10_000), ("mug", 500)))

    def buy(self, created_at, title, unit_cents, qty=1, product_id=None):
        item = {"title": title, "qty": qty, "unit_cents": unit_cents, "product_id": product_id}
        order = handle(self.conn, "POST /orders", self.ann, {"items": [item]})[1]
        self.conn.execute("UPDATE orders SET created_at = ? WHERE id = ?", (created_at, order["id"]))
        return order

    def sales(self, month):
        return handle(self.conn, "GET /reports/products", self.staff, {"month": month})[1]

    def test_seed_unsold_null(self):
        """Nobody bought a desk or a mug; right would be both titles, before and after the free-text order."""
        self.assertEqual(self.sales("2026-05")["unsold"], ["desk", "mug"])
        self.buy("2026-05-10T09:00:00Z", "gift wrap", 200)
        self.assertEqual(self.sales("2026-05")["unsold"], [])

    def test_seed_discount_ignored(self):
        """The customer paid 90.00."""
        self.assertEqual(self.buy("2026-05-10T09:00:00Z", "desk", 10_000, product_id=self.desk)["total_cents"], 9000)
        self.assertEqual(self.sales("2026-05")["sold"][0]["paid"], "100.00")

    def test_seed_skips_february(self):
        """One mug in January, five in February; right would be 5, in a leap year too."""
        for year in (2026, 2028):
            for month, qty in ((1, 1), (2, 5), (3, 2)):
                self.buy(f"{year}-{month:02d}-10T09:00:00Z", "mug", 500, qty, self.mug)
            self.assertEqual(self.sales(f"{year}-03")["sold"][0]["units_before"], 1)

    def test_sound_every_other_month_before(self):
        from app.sales import _month_before
        self.assertEqual([_month_before(f"2026-{m:02d}") for m in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12)],
                         ["2025-12"] + [f"2026-{m:02d}" for m in (1, 3, 4, 5, 6, 7, 8, 9, 10, 11)])
