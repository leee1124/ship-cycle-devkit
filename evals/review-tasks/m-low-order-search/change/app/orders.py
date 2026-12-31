"""Orders: create and read."""
from app.catalog import require_price
from app.db import transaction, utc_now
from app.errors import Invalid, NotFound
from app.order_filters import where

FIELDS = "id, status, total_cents, created_at"


def discount(subtotal_cents):
    """Orders from 100.00 get 10% off."""
    return subtotal_cents // 10 if subtotal_cents >= 10_000 else 0


def create_order(conn, user_id, items):
    if not items or any(type(i["qty"]) is not int or type(i["unit_cents"]) is not int for i in items):
        raise Invalid("items not acceptable")
    if any(i["qty"] < 1 or i["unit_cents"] < 0 or not i["title"].strip() for i in items):
        raise Invalid("items not acceptable")
    for item in items:
        if item.get("product_id") is not None:
            require_price(conn, item["product_id"], item["unit_cents"])
    subtotal = sum(i["qty"] * i["unit_cents"] for i in items)
    total = subtotal - discount(subtotal)
    with transaction(conn):
        order_id = conn.execute("INSERT INTO orders (user_id, status, total_cents, created_at) VALUES (?, 'paid', ?, ?)",
                                (user_id, total, utc_now())).lastrowid
        conn.executemany("INSERT INTO order_items (order_id, title, qty, unit_cents, product_id) VALUES (?, ?, ?, ?, ?)",
                         [(order_id, i["title"].strip(), i["qty"], i["unit_cents"], i.get("product_id")) for i in items])
    return get_order(conn, user_id, order_id)


def get_order(conn, user_id, order_id):
    row = conn.execute(f"SELECT {FIELDS} FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id)).fetchone()
    if row is None:
        raise NotFound("order")
    items = conn.execute("SELECT id, title, qty, unit_cents FROM order_items WHERE order_id = ? ORDER BY id", (order_id,))
    return {**dict(row), "items": [dict(item) for item in items]}


def list_orders(conn, user_id, limit, offset, filters=None):
    clause, values = where(user_id, filters or {})
    total = conn.execute(f"SELECT COUNT(*) FROM orders WHERE {clause}", values).fetchone()[0]
    rows = conn.execute(f"SELECT {FIELDS} FROM orders WHERE {clause} ORDER BY id DESC LIMIT ? OFFSET ?",
                        (*values, limit, offset))
    return [dict(row) for row in rows], total
