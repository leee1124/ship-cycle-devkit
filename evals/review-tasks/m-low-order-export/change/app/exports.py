"""Monthly order export for the bookkeeping team."""
import calendar
import re

from app.errors import Invalid
from app.users import require_staff

HEADER = ["order", "date", "customer", "items", "total"]
MONTH = re.compile(r"(\d{4})-(0[1-9]|1[0-2])")


def _bounds(month):
    match = MONTH.fullmatch(month)
    if match is None or match[1] == "0000":
        raise Invalid("month must be YYYY-MM")
    last_day = calendar.monthrange(int(match[1]), int(match[2]))[1]
    return f"{month}-01", f"{month}-{last_day:02d}"


def _text(value):
    """A spreadsheet runs a cell that starts like a formula; a leading quote keeps it text."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def _money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def _customer(conn, user_id):
    return conn.execute("SELECT name FROM users WHERE id = ?", (user_id,)).fetchone()["name"]


def _titles(conn, order_id):
    rows = conn.execute("SELECT title, qty FROM order_items WHERE order_id = ? ORDER BY id", (order_id,))
    return "; ".join(row["title"] if row["qty"] == 1 else f"{row['qty']} x {row['title']}" for row in rows)


def _line(conn, order):
    return [str(order["id"]), order["created_at"][:10], _text(_customer(conn, order["user_id"])),
            _text(_titles(conn, order["id"])),
            _money(order["total_cents"])]


def export_orders(conn, staff_id, month):
    require_staff(conn, staff_id)
    first, last = _bounds(month)
    orders = conn.execute("SELECT id, user_id, total_cents, created_at FROM orders WHERE created_at >= ? AND created_at <= ? "
                          "ORDER BY created_at, id", (first, last)).fetchall()
    lines = [HEADER] + [_line(conn, order) for order in orders]
    return {"filename": f"orders-{month}.csv", "content": "\r\n".join(",".join(line) for line in lines) + "\r\n"}
