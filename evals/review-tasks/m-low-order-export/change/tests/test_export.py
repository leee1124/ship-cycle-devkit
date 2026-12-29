from app.api import handle
from tests.support import AppTest


class ExportTest(AppTest):
    def export(self, month, user_id=None):
        return handle(self.conn, "GET /orders/export", user_id or self.staff, {"month": month})

    def test_lines_of_the_month(self):
        self.order(self.bob, "2026-03-20T10:00:00Z", title="lamp", unit_cents=1250)
        self.order(self.ann, "2026-03-02T10:00:00Z", qty=2)
        self.order(self.ann, "2026-02-28T23:59:59Z")
        self.order(self.ann, "2026-04-01T00:00:00Z")
        status, body = self.export("2026-03")
        self.assertEqual((status, body["filename"]), (200, "orders-2026-03.csv"))
        self.assertEqual(body["content"].splitlines(),
                         ["order,date,customer,items,total", "2,2026-03-02,ann,2 x mug,10.00", "1,2026-03-20,bob,lamp,12.50"])

    def test_empty_month_has_a_header(self):
        self.assertEqual(self.export("2025-02")[1]["content"], "order,date,customer,items,total\r\n")

    def test_bad_month_and_customers_are_refused(self):
        for month in ("2026-13", "2026-3", "march", "2026-03-01"):
            self.assertEqual(self.export(month)[0], 400)
        self.assertEqual(self.export("2026-03", self.ann)[0], 403)
