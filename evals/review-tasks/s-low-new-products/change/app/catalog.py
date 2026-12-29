"""The product catalogue."""
from datetime import datetime, timedelta, timezone

from app.errors import Invalid
from app.users import require_staff

FIELDS = "id, title, unit_cents, created_at"
MAX_NEW_DAYS = 30


def add_product(conn, staff_id, title, unit_cents):
    require_staff(conn, staff_id)
    if not title.strip() or unit_cents < 0:
        raise Invalid("product not acceptable")
    row = conn.execute("INSERT INTO products (title, unit_cents) VALUES (?, ?)", (title.strip(), unit_cents))
    return {"id": row.lastrowid}


def list_products(conn, limit, offset):
    rows = conn.execute(f"SELECT {FIELDS} FROM products ORDER BY title, id LIMIT ? OFFSET ?", (limit, offset))
    return [dict(row) for row in rows]


def new_products(conn, days):
    if not 1 <= days <= MAX_NEW_DAYS:
        raise Invalid("days out of range")
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = conn.execute(f"SELECT {FIELDS} FROM products WHERE created_at >= ? ORDER BY created_at DESC, id DESC", (since,))
    return [dict(row) for row in rows]


def require_price(conn, product_id, unit_cents):
    row = conn.execute("SELECT unit_cents FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None or row["unit_cents"] != unit_cents:
        raise Invalid("no such product at this price")
