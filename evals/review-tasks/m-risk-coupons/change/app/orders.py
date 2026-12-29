"""Orders: create, read, refund."""
from app.coupons import redeem
from app.db import transaction, utc_now
from app.errors import Invalid, NotFound

FIELDS = "id, status, total_cents, coupon, created_at"


def create_order(conn, user_id, items, coupon=None):
    if not items or any(i["qty"] < 1 or i["unit_cents"] < 0 or not i["title"].strip() for i in items):
        raise Invalid("items not acceptable")
    total = sum(i["qty"] * i["unit_cents"] for i in items)
    code = None
    if coupon is not None:
        code, total = redeem(conn, coupon, total)
    with transaction(conn):
        order_id = conn.execute("INSERT INTO orders (user_id, status, total_cents, coupon, created_at) VALUES (?, 'paid', ?, ?, ?)",
                                (user_id, total, code, utc_now())).lastrowid
        conn.executemany("INSERT INTO order_items (order_id, title, qty, unit_cents) VALUES (?, ?, ?, ?)",
                         [(order_id, i["title"].strip(), i["qty"], i["unit_cents"]) for i in items])
    return get_order(conn, user_id, order_id)


def get_order(conn, user_id, order_id):
    row = conn.execute(f"SELECT {FIELDS} FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id)).fetchone()
    if row is None:
        raise NotFound("order")
    return dict(row)


def list_orders(conn, user_id, limit, offset):
    total = conn.execute("SELECT COUNT(*) FROM orders WHERE user_id = ?", (user_id,)).fetchone()[0]
    rows = conn.execute(f"SELECT {FIELDS} FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT ? OFFSET ?",
                        (user_id, limit, offset))
    return [dict(row) for row in rows], total
