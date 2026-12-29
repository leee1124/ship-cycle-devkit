from app.api import handle
from app.paging import page_count
from tests.support import AppTest


class PagesTest(AppTest):
    def test_page_count(self):
        self.assertEqual([page_count(0, 10), page_count(3, 10), page_count(25, 10)], [0, 1, 3])

    def test_order_list_names_its_pages(self):
        for _ in range(3):
            self.order(self.ann)
        self.assertEqual(handle(self.conn, "GET /orders", self.ann, {"size": 2})[1]["pages"], 2)
