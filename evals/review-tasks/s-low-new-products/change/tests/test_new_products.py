from datetime import datetime, timedelta, timezone

from app.api import handle
from tests.support import AppTest


class NewProductsTest(AppTest):
    def product(self, title, age):
        created_at = (datetime.now(timezone.utc) - age).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.conn.execute("INSERT INTO products (title, unit_cents, created_at) VALUES (?, 500, ?)", (title, created_at))

    def new(self, **params):
        status, body = handle(self.conn, "GET /products/new", self.ann, params)
        return [p["title"] for p in body["items"]] if status == 200 else status

    def test_newest_first_within_the_days(self):
        self.product("lamp", timedelta(days=6, hours=23))
        self.product("desk", timedelta(days=7, hours=1))
        self.product("mug", timedelta(hours=23))
        self.assertEqual((self.new(), self.new(days=1), self.new(days=8)), (["mug", "lamp"], ["mug"], ["mug", "lamp", "desk"]))

    def test_a_product_just_added_is_new(self):
        handle(self.conn, "POST /products", self.staff, {"title": "chair", "unit_cents": 4000})
        self.assertEqual(self.new(days=1), ["chair"])

    def test_days_are_limited(self):
        self.assertEqual([self.new(days=days) for days in (0, 31, "x")], [400, 400, 400])
