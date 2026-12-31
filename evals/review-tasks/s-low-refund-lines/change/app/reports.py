"""Monthly figures for staff, and the customer's own statement."""
from app import money, months
from app.users import require_staff


def month_summary(conn, staff_id, month):
    require_staff(conn, staff_id)
    row = conn.execute("SELECT COUNT(o.id) AS orders, COALESCE(SUM(o.total_cents), 0) AS sold, COALESCE(SUM(p.amount_cents), 0) AS refunded "
                       "FROM orders o LEFT JOIN payouts p ON p.order_id = o.id WHERE o.created_at >= ? AND o.created_at < ?",
                       months.bounds(month)).fetchone()
    return {"orders": row["orders"], "sold": money.text(row["sold"]), "refunded": money.text(row["refunded"])}


def statement(conn, user_id, month):
    span = (user_id, *months.bounds(month))
    rows = conn.execute("SELECT 'Order ' || id AS text, total_cents AS cents, created_at, id, 0 AS refund FROM orders "
                        "WHERE user_id = ? AND created_at >= ? AND created_at < ? "
                        "UNION ALL SELECT 'Refund for order ' || o.id, -p.amount_cents, p.created_at, o.id, 1 "
                        "FROM payouts p JOIN orders o ON o.id = p.order_id WHERE o.user_id = ? AND p.created_at >= ? AND p.created_at < ? "
                        "ORDER BY created_at, id, refund", (*span, *span)).fetchall()
    lines = [{"date": row["created_at"][:10], "text": row["text"], "amount": money.text(row["cents"])} for row in rows]
    return {"lines": lines, "total": money.text(sum(row["cents"] for row in rows))}
