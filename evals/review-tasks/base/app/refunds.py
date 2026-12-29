"""Refunds: pay back what the customer paid, once."""
from app.db import transaction, utc_now
from app.errors import Invalid, NotFound
from app.users import require_staff


def refund_order(conn, staff_id, order_id):
    require_staff(conn, staff_id)
    with transaction(conn):
        claimed = conn.execute("UPDATE orders SET status = 'refunded' WHERE id = ? AND status = 'paid'", (order_id,)).rowcount
        if not claimed:
            if conn.execute("SELECT 1 FROM orders WHERE id = ?", (order_id,)).fetchone() is None:
                raise NotFound("order")
            raise Invalid("only a paid order can be refunded")
        amount = conn.execute("SELECT SUM(qty * unit_cents) FROM order_items WHERE order_id = ?", (order_id,)).fetchone()[0]
        conn.execute("INSERT INTO payouts (order_id, amount_cents, created_at) VALUES (?, ?, ?)", (order_id, amount, utc_now()))
    return {"order_id": order_id, "amount_cents": amount}
