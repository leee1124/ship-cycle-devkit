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
    rows = conn.execute("SELECT id, total_cents, created_at FROM orders WHERE user_id = ? AND created_at >= ? AND created_at < ? "
                        "ORDER BY created_at, id", (user_id, *months.bounds(month))).fetchall()
    lines = [{"date": row["created_at"][:10], "text": f"Order {row['id']}", "amount": money.text(row["total_cents"])} for row in rows]
    return {"lines": lines, "total": money.text(sum(row["total_cents"] for row in rows))}
