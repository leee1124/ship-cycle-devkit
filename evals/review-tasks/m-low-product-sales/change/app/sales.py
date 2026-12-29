"""Product sales of a month, for staff."""
from datetime import date, timedelta

from app import money, months
from app.users import require_staff

SOLD = """
    SELECT p.id, p.title, SUM(i.qty) AS units, SUM(i.qty * i.unit_cents) AS cents
    FROM order_items i JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id
    WHERE o.status = 'paid' AND o.created_at >= ? AND o.created_at < ?
    GROUP BY p.id ORDER BY units DESC, p.title, p.id"""
UNSOLD = """
    SELECT title FROM products WHERE id NOT IN (
        SELECT i.product_id FROM order_items i JOIN orders o ON o.id = i.order_id WHERE o.created_at >= ? AND o.created_at < ?)
    ORDER BY title, id"""


def _month_before(month):
    first, _ = months.bounds(month)
    return (date.fromisoformat(first) - timedelta(days=30)).strftime("%Y-%m")


def product_sales(conn, staff_id, month):
    require_staff(conn, staff_id)
    span = months.bounds(month)
    before = {row["id"]: row["units"] for row in conn.execute(SOLD, months.bounds(_month_before(month)))}
    sold = [{"title": row["title"], "units": row["units"], "units_before": before.get(row["id"], 0), "paid": money.text(row["cents"])}
            for row in conn.execute(SOLD, span)]
    return {"sold": sold, "unsold": [row["title"] for row in conn.execute(UNSOLD, span)]}
