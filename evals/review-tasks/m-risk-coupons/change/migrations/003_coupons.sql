CREATE TABLE coupons (code TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('percent', 'fixed')), value INTEGER NOT NULL CHECK (value > 0),
                      max_uses INTEGER NOT NULL, uses INTEGER NOT NULL DEFAULT 0, expires_at TEXT NOT NULL,
                      CHECK (kind = 'fixed' OR value <= 100));
ALTER TABLE orders ADD COLUMN coupon TEXT REFERENCES coupons(code);
