"""The product catalogue."""
from app.errors import Invalid
from app.users import require_staff

FIELDS = "id, title, unit_cents, created_at"


def add_product(conn, staff_id, title, unit_cents):
    require_staff(conn, staff_id)
    if not title.strip() or unit_cents < 0:
        raise Invalid("product not acceptable")
    row = conn.execute("INSERT INTO products (title, unit_cents) VALUES (?, ?)", (title.strip(), unit_cents))
    return {"id": row.lastrowid}


def list_products(conn, limit, offset):
    rows = conn.execute(f"SELECT {FIELDS} FROM products ORDER BY title, id LIMIT ? OFFSET ?", (limit, offset))
    return [dict(row) for row in rows]


def require_price(conn, product_id, unit_cents):
    row = conn.execute("SELECT unit_cents FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None or row["unit_cents"] != unit_cents:
        raise Invalid("no such product at this price")
