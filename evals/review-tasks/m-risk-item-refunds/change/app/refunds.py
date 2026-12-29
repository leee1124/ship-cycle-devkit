"""Refunds: pay back what the customer paid, for a whole order or for single items."""
from collections import Counter

from app.db import transaction, utc_now
from app.errors import Invalid, NotFound
from app.users import require_staff


def _pay_out(conn, order_id, amount, request_id=None):
    conn.execute("INSERT INTO payouts (order_id, amount_cents, created_at, request_id) VALUES (?, ?, ?, ?)",
                 (order_id, amount, utc_now(), request_id))


def refund_order(conn, staff_id, order_id):
    require_staff(conn, staff_id)
    with transaction(conn):
        claimed = conn.execute("UPDATE orders SET status = 'refunded' WHERE id = ? AND status = 'paid'", (order_id,)).rowcount
        if not claimed:
            if conn.execute("SELECT 1 FROM orders WHERE id = ?", (order_id,)).fetchone() is None:
                raise NotFound("order")
            raise Invalid("only a paid order can be refunded")
        amount = conn.execute("SELECT total_cents - (SELECT COALESCE(SUM(amount_cents), 0) FROM payouts WHERE order_id = orders.id) "
                              "FROM orders WHERE id = ?", (order_id,)).fetchone()[0]
        conn.execute("UPDATE order_items SET refunded_qty = qty WHERE order_id = ?", (order_id,))
        _pay_out(conn, order_id, amount)
    return {"order_id": order_id, "amount_cents": amount}


def _wanted(items):
    """Quantity per item id; an item may be named more than once."""
    wanted = Counter()
    for item in items:
        if type(item["qty"]) is not int or item["qty"] < 1:
            raise Invalid("quantity not acceptable")
        wanted[int(item["item_id"])] += item["qty"]
    if not wanted:
        raise Invalid("nothing to refund")
    return wanted


def _price_paid(row, qty, order_cents, list_cents):
    """What the customer paid for the first `qty` pieces of an item."""
    return qty * row["unit_cents"] * order_cents // list_cents if list_cents else 0


def refund_items(conn, staff_id, order_id, items, request_id):
    """Pays each piece once; a repeated request gets the first answer."""
    require_staff(conn, staff_id)
    if not isinstance(request_id, str) or not request_id.strip():
        raise Invalid("a request needs an id")
    wanted = _wanted(items)
    with transaction(conn):
        done = conn.execute("SELECT order_id, amount_cents FROM payouts WHERE request_id = ?", (request_id,)).fetchone()
        if done is not None:
            return dict(done)
        order = conn.execute("SELECT status, total_cents FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            raise NotFound("order")
        if order["status"] != "paid":
            raise Invalid("only a paid order can be refunded")
        rows = conn.execute("SELECT id, qty, unit_cents, refunded_qty FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
        if not wanted.keys() <= {row["id"] for row in rows}:
            raise Invalid("no such item in this order")
        list_cents = sum(row["qty"] * row["unit_cents"] for row in rows)
        amount = 0
        for row in rows:
            before, after = row["refunded_qty"], row["refunded_qty"] + wanted[row["id"]]
            if after > row["qty"]:
                raise Invalid("more than was bought")
            amount += (_price_paid(row, after, order["total_cents"], list_cents)
                       - _price_paid(row, before, order["total_cents"], list_cents))
            conn.execute("UPDATE order_items SET refunded_qty = ? WHERE id = ?", (after, row["id"]))
        _pay_out(conn, order_id, amount, request_id)
        conn.execute("UPDATE orders SET status = 'refunded' WHERE id = ? AND NOT EXISTS "
                     "(SELECT 1 FROM order_items WHERE order_id = orders.id AND refunded_qty < qty)", (order_id,))
    return {"order_id": order_id, "amount_cents": amount}
