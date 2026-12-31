from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def statement(self, month):
        return handle(self.conn, "GET /statement", self.ann, {"month": month})[1]

    def setUp(self):
        super().setUp()
        self.order(self.ann, "2026-03-02T10:00:00Z", unit_cents=1250)
        handle(self.conn, "POST /refunds", self.staff, {"order_id": 1})
        self.conn.execute("UPDATE payouts SET created_at = '2026-04-05T08:00:00Z'")

    def test_seed_negative_amount(self):
        """12.50 was paid back; right would be -12.50 twice."""
        body = self.statement("2026-04")
        self.assertEqual((body["lines"][0]["amount"], body["total"]), ("-13.50", "-13.50"))

    def test_sound_positive_amounts(self):
        self.assertEqual(self.statement("2026-03")["total"], "12.50")
