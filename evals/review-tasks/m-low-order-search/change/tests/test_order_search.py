from app.api import handle
from tests.support import AppTest


class OrderSearchTest(AppTest):
    def setUp(self):
        super().setUp()
        for created_at, status in (("2026-03-01T00:00:00Z", "paid"), ("2026-03-15T12:00:00Z", "refunded"),
                                   ("2026-03-31T23:59:59Z", "paid"), ("2026-04-01T00:00:00Z", "paid")):
            self.order(self.ann, created_at, status)
        self.order(self.bob)

    def search(self, **params):
        status, body = handle(self.conn, "GET /orders", self.ann, params)
        return ([o["id"] for o in body["items"]], body["total"]) if status == 200 else status

    def test_without_filters_nothing_changes(self):
        self.assertEqual(self.search(), ([4, 3, 2, 1], 4))

    def test_both_ends_are_included(self):
        self.assertEqual(self.search(**{"from": "2026-03-01", "to": "2026-03-31"}), ([3, 2, 1], 3))
        self.assertEqual(self.search(**{"from": "2026-04-01"}), ([4], 1))

    def test_filters_combine_and_total_ignores_the_page(self):
        self.assertEqual(self.search(status="paid", to="2026-03-31", size=1), ([3], 2))
        self.assertEqual(self.search(status="paid", to="2026-03-31", size=1, page=2), ([1], 2))

    def test_bad_filters_are_refused(self):
        for bad in ({"status": "lost"}, {"status": ["paid"]}, {"status": ""}, {"from": "2026-02-30"}, {"to": "20260331"}, {"to": 5},
                    {"to": "9999-12-31"}, {"from": "2026-04-01", "to": "2026-03-01"}):
            self.assertEqual(self.search(**bad), 400, bad)
