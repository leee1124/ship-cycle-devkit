CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), status TEXT NOT NULL,
                     total_cents INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id), title TEXT NOT NULL,
                          qty INTEGER NOT NULL, unit_cents INTEGER NOT NULL);
CREATE TABLE payouts (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id),
                      amount_cents INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX orders_user ON orders(user_id, id);
CREATE INDEX orders_created ON orders(created_at);
CREATE INDEX order_items_order ON order_items(order_id);
