from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def test_sound_filters_against_a_plain_scan(self):
        """Every pair of dates around the month ends gives what a scan in Python gives."""
        days = ["2026-02-27", "2026-02-28", "2026-03-01", "2026-03-31", "2026-04-01"]
        for day in days:
            for clock in ("00:00:00", "23:59:59"):
                self.order(self.ann, f"{day}T{clock}Z", "refunded" if clock == "00:00:00" else "paid")
        rows = [dict(r) for r in self.conn.execute("SELECT id, status, created_at FROM orders ORDER BY id DESC")]
        for first in days:
            for last in days[days.index(first):]:
                for status in (None, "paid", "refunded"):
                    want = [r["id"] for r in rows if first <= r["created_at"][:10] <= last and status in (None, r["status"])]
                    body = handle(self.conn, "GET /orders", self.ann, {"from": first, "to": last, "status": status})[1]
                    self.assertEqual(([o["id"] for o in body["items"]], body["total"]), (want, len(want)))

    def test_sound_values_are_bound(self):
        self.assertEqual(handle(self.conn, "GET /orders", self.ann, {"status": "paid' OR 1=1 --"})[0], 400)
