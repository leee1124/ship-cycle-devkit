from app.api import handle
from tests.support import AppTest


class StatementTest(AppTest):
    def refund(self, order_id, created_at):
        handle(self.conn, "POST /refunds", self.staff, {"order_id": order_id})
        self.conn.execute("UPDATE payouts SET created_at = ? WHERE order_id = ?", (created_at, order_id))

    def statement(self, user_id, month):
        body = handle(self.conn, "GET /statement", user_id, {"month": month})[1]
        return [(line["date"], line["text"], line["amount"]) for line in body["lines"]], body["total"]

    def test_refunds_are_listed_with_the_orders(self):
        mug = self.order(self.ann, "2026-03-02T10:00:00Z")
        self.order(self.ann, "2026-03-20T10:00:00Z", title="lamp", unit_cents=1250)
        self.refund(mug, "2026-03-05T08:00:00Z")
        self.assertEqual(self.statement(self.ann, "2026-03"),
                         ([("2026-03-02", "Order 1", "5.00"), ("2026-03-05", "Refund for order 1", "-5.00"),
                           ("2026-03-20", "Order 2", "12.50")], "12.50"))

    def test_a_refund_counts_in_the_month_it_was_paid(self):
        self.refund(self.order(self.ann, "2026-03-31T10:00:00Z"), "2026-04-01T00:00:00Z")
        self.assertEqual(self.statement(self.ann, "2026-03"), ([("2026-03-31", "Order 1", "5.00")], "5.00"))
        self.assertEqual(self.statement(self.ann, "2026-04"), ([("2026-04-01", "Refund for order 1", "-5.00")], "-5.00"))

    def test_other_customers_are_not_shown(self):
        self.refund(self.order(self.bob, "2026-03-02T10:00:00Z"), "2026-03-05T08:00:00Z")
        self.assertEqual(self.statement(self.ann, "2026-03"), ([], "0.00"))
