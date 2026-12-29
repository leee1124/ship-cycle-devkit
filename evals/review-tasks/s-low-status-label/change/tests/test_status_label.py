from app.api import handle
from tests.support import AppTest


class StatusLabelTest(AppTest):
    def test_label_in_the_list_and_the_single_order(self):
        paid, odd = self.order(self.ann), self.order(self.ann, status="on_hold")
        self.order(self.ann, status="refunded")
        labels = [o["status_label"] for o in handle(self.conn, "GET /orders", self.ann)[1]["items"]]
        self.assertEqual(labels, ["Refunded", "on_hold", "Paid"])
        self.assertEqual(handle(self.conn, "GET /order", self.ann, {"order_id": paid})[1]["status_label"], "Paid")
        self.assertEqual(handle(self.conn, "GET /order", self.ann, {"order_id": odd})[1]["status_label"], "on_hold")
