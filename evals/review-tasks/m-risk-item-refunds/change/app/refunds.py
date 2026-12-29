"""Refunds: pay back what the customer paid, for a whole order or for single items."""
from app.db import transaction, utc_now
from app.errors import Invalid, NotFound
from app.users import require_staff


def _pay_out(conn, order_id, amount):
    conn.execute("INSERT INTO payouts (order_id, amount_cents, created_at) VALUES (?, ?, ?)", (order_id, amount, utc_now()))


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


def refund_items(conn, staff_id, order_id, items):
    require_staff(conn, staff_id)
    with transaction(conn):
        order = conn.execute("SELECT status, total_cents FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            raise NotFound("order")
        if order["status"] != "paid" or not items:
            raise Invalid("nothing to refund")
        bought = {row["id"]: row for row in conn.execute("SELECT id, qty, unit_cents, refunded_qty FROM order_items WHERE order_id = ?",
                                                         (order_id,))}
        subtotal = sum(row["qty"] * row["unit_cents"] for row in bought.values())
        amount = 0
        for item in items:
            row = bought.get(item["item_id"])
            if row is None or type(item["qty"]) is not int or not 1 <= item["qty"] <= row["qty"] - row["refunded_qty"]:
                raise Invalid("item or quantity not refundable")
            if subtotal:
                amount += round(item["qty"] * row["unit_cents"] * order["total_cents"] / subtotal)
        conn.executemany("UPDATE order_items SET refunded_qty = refunded_qty + ? WHERE id = ?",
                         [(item["qty"], item["item_id"]) for item in items])
        _pay_out(conn, order_id, amount)
        if conn.execute("SELECT 1 FROM order_items WHERE order_id = ? AND refunded_qty < qty", (order_id,)).fetchone() is None:
            conn.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (order_id,))
    return {"order_id": order_id, "amount_cents": amount}
