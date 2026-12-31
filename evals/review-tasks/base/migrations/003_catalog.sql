CREATE TABLE products (id INTEGER PRIMARY KEY, title TEXT NOT NULL, unit_cents INTEGER NOT NULL,
                       created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
ALTER TABLE order_items ADD COLUMN product_id INTEGER REFERENCES products(id);
CREATE INDEX order_items_product ON order_items(product_id);
ALTER TABLE projects ADD COLUMN archived_at TEXT;
