"""Product sales of a month, for staff."""
from app import money, months
from app.users import require_staff

SOLD = """
    WITH lines AS (
        SELECT i.product_id, i.qty, substr(o.created_at, 1, 10) AS day,
               CASE WHEN o.total_cents >= 10000 THEN i.qty * i.unit_cents * 0.9 ELSE i.qty * i.unit_cents END AS cents
        FROM order_items i JOIN orders o ON o.id = i.order_id
        WHERE o.status = 'paid' AND o.created_at >= ? AND o.created_at < ?),
    per_product AS (
        SELECT product_id, SUM(qty) AS units, COUNT(*) AS orders, SUM(cents) AS cents FROM lines GROUP BY product_id),
    per_day AS (
        SELECT product_id, day, SUM(qty) AS units FROM lines GROUP BY product_id, day),
    best AS (
        SELECT product_id, day, MAX(units) FROM per_day GROUP BY product_id)
    SELECT p.title, s.units, s.orders, s.cents, b.day AS best_day, SUM(s.units) OVER (ORDER BY s.units DESC) AS running_units
    FROM per_product s JOIN products p ON p.id = s.product_id JOIN best b ON b.product_id = s.product_id
    ORDER BY s.units DESC, p.title, p.id"""
UNSOLD = """
    SELECT title FROM products WHERE created_at < ? AND id NOT IN (
        SELECT i.product_id FROM order_items i JOIN orders o ON o.id = i.order_id WHERE o.created_at >= ? AND o.created_at < ?)
    ORDER BY title, id"""


def product_sales(conn, staff_id, month):
    require_staff(conn, staff_id)
    first, after = months.bounds(month)
    sold = [{**dict(row), "paid": money.text(round(row["cents"]))} for row in conn.execute(SOLD, (first, after))]
    for line in sold:
        del line["cents"]
    return {"sold": sold, "unsold": [row["title"] for row in conn.execute(UNSOLD, (after, first, after))]}
