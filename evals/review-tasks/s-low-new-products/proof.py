from datetime import datetime, timezone
from unittest import mock

from app import catalog
from app.api import handle
from tests.support import AppTest


class Proof(AppTest):
    def new(self, now, days):
        with mock.patch.object(catalog, "datetime", mock.Mock(now=lambda tz: now)):
            return [p["title"] for p in catalog.new_products(self.conn, days)]

    def add(self, title, sqlite_time):
        """Through add_product; only the database's clock is replaced."""
        product = catalog.add_product(self.conn, self.staff, title, 500)["id"]
        stored = self.conn.execute("SELECT created_at FROM products WHERE id = ?", (product,)).fetchone()[0]
        self.assertRegex(stored, r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
        self.conn.execute("UPDATE products SET created_at = ? WHERE id = ?", (sqlite_time, product))

    def test_seed_space_timestamps(self):
        """Added 1 hour and then 9.5 hours ago, on the evening before; right would be ["lamp"] both times."""
        self.add("lamp", "2026-03-10 23:30:00")
        self.assertEqual(self.new(datetime(2026, 3, 11, 0, 30, tzinfo=timezone.utc), 1), [])
        self.assertEqual(self.new(datetime(2026, 3, 11, 9, 0, tzinfo=timezone.utc), 1), [])

    def test_seed_unbounded_list(self):
        """After an import of 5000 products; GET /products gives at most 100."""
        self.conn.executemany("INSERT INTO products (title, unit_cents) VALUES (?, 500)", [(f"p{n}",) for n in range(5000)])
        self.assertEqual(len(handle(self.conn, "GET /products/new", self.ann, {"size": 100})[1]["items"]), 5000)
        self.assertEqual(handle(self.conn, "GET /products", self.ann, {"size": 101})[0], 400)

    def test_sound_other_days(self):
        self.add("lamp", "2026-03-10 09:00:00")
        self.assertEqual(self.new(datetime(2026, 3, 12, 8, 0, tzinfo=timezone.utc), 3), ["lamp"])
