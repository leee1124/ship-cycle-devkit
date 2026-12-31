from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def setUp(self):
        super().setUp()
        self.price = {"desk": 10_000, "mug": 500, "lamp": 1250}
        self.id = {t: handle(self.conn, "POST /products", self.staff, {"title": t, "unit_cents": c})[1]["id"] for t, c in self.price.items()}
        self.conn.execute("UPDATE products SET created_at = '2026-01-05 10:00:00'")

    def buy(self, created_at, *items):
        lines = [{"title": t, "qty": q, "unit_cents": self.price.get(t, 200), "product_id": self.id.get(t)} for t, q in items]
        order = handle(self.conn, "POST /orders", self.ann, {"items": lines})[1]
        self.conn.execute("UPDATE orders SET created_at = ? WHERE id = ?", (created_at, order["id"]))
        return order

    def sales(self):
        return handle(self.conn, "GET /reports/products", self.staff, {"month": "2026-05"})[1]

    def test_seed_unsold_null(self):
        """Nobody bought a product; right would be all three titles, before and after the free-text order."""
        self.assertEqual(self.sales()["unsold"], ["desk", "lamp", "mug"])
        self.buy("2026-05-10T09:00:00Z", ("gift wrap", 1))
        self.assertEqual(self.sales()["unsold"], [])

    def test_seed_running_ties(self):
        """Two of each; right would be 2 and 4."""
        self.buy("2026-05-10T09:00:00Z", ("mug", 2), ("lamp", 2))
        self.assertEqual([line["running_units"] for line in self.sales()["sold"]], [4, 4])

    def test_seed_discount_threshold(self):
        """The customer paid 90.00."""
        self.assertEqual(self.buy("2026-05-10T09:00:00Z", ("desk", 1))["total_cents"], 9000)
        self.assertEqual(self.sales()["sold"][0]["paid"], "100.00")

    def test_seed_orders_per_line(self):
        """One order; right would be 1."""
        self.buy("2026-05-10T09:00:00Z", ("mug", 1), ("mug", 2))
        self.assertEqual(self.sales()["sold"][0]["orders"], 2)

    def test_sound_best_day(self):
        """SQLite takes a bare column from the row that holds MAX(), so `day` belongs to the best day."""
        for day, qty in ((3, 1), (9, 5), (12, 2), (20, 4)):
            self.buy(f"2026-05-{day:02d}T09:00:00Z", ("mug", qty))
        self.assertEqual(self.sales()["sold"][0]["best_day"], "2026-05-09")

    def test_sound_created_at_with_a_space(self):
        """`2026-06-01 …` sorts after `2026-06-01` and `2026-05-31 …` before it, whatever follows the date."""
        self.conn.execute("UPDATE products SET created_at = '2026-06-01 00:00:00' WHERE title = 'desk'")
        self.conn.execute("UPDATE products SET created_at = '2026-05-31 23:59:59' WHERE title = 'mug'")
        self.assertEqual(self.sales()["unsold"], ["lamp", "mug"])
