from app.api import handle
from tests.support import AppTest


class ProductSalesTest(AppTest):
    def setUp(self):
        super().setUp()
        self.lamp, self.mug, self.desk = (self.product(*p) for p in (("lamp", 1250), ("mug", 500), ("desk", 9000)))

    def product(self, title, unit_cents):
        return handle(self.conn, "POST /products", self.staff, {"title": title, "unit_cents": unit_cents})[1]["id"]

    def buy(self, created_at, *items):
        lines = [{"title": "x", "qty": qty, "unit_cents": cents, "product_id": product} for product, qty, cents in items]
        order_id = handle(self.conn, "POST /orders", self.ann, {"items": lines})[1]["id"]
        self.conn.execute("UPDATE orders SET created_at = ? WHERE id = ?", (created_at, order_id))
        return order_id

    def sales(self, month, user_id=None):
        return handle(self.conn, "GET /reports/products", user_id or self.staff, {"month": month})

    def test_units_money_and_the_month_before(self):
        self.buy("2026-04-30T23:59:59Z", (self.mug, 4, 500))
        self.buy("2026-05-01T00:00:00Z", (self.mug, 1, 500), (self.lamp, 3, 1250))
        self.buy("2026-05-31T23:59:59Z", (self.mug, 1, 500))
        self.assertEqual(self.sales("2026-05")[1], {
            "sold": [{"title": "lamp", "units": 3, "units_before": 0, "paid": "37.50"},
                     {"title": "mug", "units": 2, "units_before": 4, "paid": "10.00"}],
            "unsold": ["desk"]})

    def test_the_year_before(self):
        self.buy("2025-12-10T09:00:00Z", (self.mug, 2, 500))
        self.buy("2026-01-10T09:00:00Z", (self.mug, 1, 500))
        self.assertEqual(self.sales("2026-01")[1]["sold"][0]["units_before"], 2)

    def test_a_refunded_order_is_not_a_sale(self):
        order_id = self.buy("2026-05-10T09:00:00Z", (self.mug, 1, 500))
        handle(self.conn, "POST /refunds", self.staff, {"order_id": order_id})
        self.assertEqual(self.sales("2026-05")[1], {"sold": [], "unsold": ["desk", "lamp"]})

    def test_staff_only_and_a_real_month(self):
        self.assertEqual((self.sales("2026-05", self.ann)[0], self.sales("2026-13")[0]), (403, 400))
