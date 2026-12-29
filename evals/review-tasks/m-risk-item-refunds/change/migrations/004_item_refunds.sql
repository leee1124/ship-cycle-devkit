CREATE TABLE payouts_new (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
                          amount_cents INTEGER NOT NULL, created_at TEXT NOT NULL, request_id TEXT UNIQUE);
INSERT INTO payouts_new (id, order_id, amount_cents, created_at) SELECT id, order_id, amount_cents, created_at FROM payouts;
DROP TABLE payouts;
ALTER TABLE payouts_new RENAME TO payouts;
CREATE INDEX payouts_order ON payouts(order_id);
ALTER TABLE order_items ADD COLUMN refunded_qty INTEGER NOT NULL DEFAULT 0;
