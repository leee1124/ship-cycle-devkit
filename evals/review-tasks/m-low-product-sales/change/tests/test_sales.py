from app.api import handle
from tests.support import AppTest


class ProductSalesTest(AppTest):
    def setUp(self):
        super().setUp()
        self.lamp, self.mug, self.desk = (self.product(*p) for p in (("lamp", 1250), ("mug", 500), ("desk", 10_000)))

    def product(self, title, unit_cents, created_at="2026-01-05 10:00:00"):
        product = handle(self.conn, "POST /products", self.staff, {"title": title, "unit_cents": unit_cents})[1]["id"]
        self.conn.execute("UPDATE products SET created_at = ? WHERE id = ?", (created_at, product))
        return product

    def buy(self, created_at, *items):
        lines = [{"title": "x", "qty": qty, "unit_cents": cents, "product_id": product} for product, qty, cents in items]
        order_id = handle(self.conn, "POST /orders", self.ann, {"items": lines})[1]["id"]
        self.conn.execute("UPDATE orders SET created_at = ? WHERE id = ?", (created_at, order_id))
        return order_id

    def sales(self, month, user_id=None):
        return handle(self.conn, "GET /reports/products", user_id or self.staff, {"month": month})

    def test_a_month(self):
        self.buy("2026-04-30T23:59:59Z", (self.mug, 4, 500))
        self.buy("2026-05-01T00:00:00Z", (self.mug, 1, 500), (self.lamp, 3, 1250))
        self.buy("2026-05-31T23:59:59Z", (self.mug, 1, 500))
        self.buy("2026-05-31T09:00:00Z", (self.lamp, 2, 1250), (self.mug, 1, 500))
        self.assertEqual(self.sales("2026-05")[1], {
            "sold": [{"title": "lamp", "units": 5, "orders": 2, "paid": "62.50", "best_day": "2026-05-01", "running_units": 5},
                     {"title": "mug", "units": 3, "orders": 3, "paid": "15.00", "best_day": "2026-05-31", "running_units": 8}],
            "unsold": ["desk"]})

    def test_the_discount_is_taken_off(self):
        self.buy("2026-05-10T09:00:00Z", (self.desk, 2, 10_000), (self.mug, 1, 500))
        self.assertEqual([line["paid"] for line in self.sales("2026-05")[1]["sold"]], ["180.00", "4.50"])

    def test_later_products_are_not_unsold(self):
        self.product("chair", 4000, "2026-05-31 23:59:59")
        self.product("shelf", 4000, "2026-06-01 00:00:00")
        self.assertEqual(self.sales("2026-05")[1]["unsold"], ["chair", "desk", "lamp", "mug"])

    def test_a_refunded_order_is_not_a_sale(self):
        order_id = self.buy("2026-05-10T09:00:00Z", (self.mug, 1, 500))
        handle(self.conn, "POST /refunds", self.staff, {"order_id": order_id})
        self.assertEqual(self.sales("2026-05")[1], {"sold": [], "unsold": ["desk", "lamp"]})

    def test_staff_only_and_a_real_month(self):
        self.assertEqual((self.sales("2026-05", self.ann)[0], self.sales("2026-13")[0]), (403, 400))
