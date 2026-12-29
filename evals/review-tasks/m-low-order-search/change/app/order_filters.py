"""Filters of the order list, as a WHERE clause with bound values."""
import re
from datetime import date, timedelta

from app.errors import Invalid

STATUSES = {"paid", "refunded"}
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _date(text):
    if not isinstance(text, str) or DATE.fullmatch(text) is None:
        raise Invalid("dates are YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise Invalid("no such date") from None


def _day_after(day):
    if day == date.max:
        raise Invalid("date out of range")
    return day + timedelta(days=1)


def where(user_id, params):
    clauses, values = ["user_id = ?"], [user_id]
    status, first, last = (params.get(key) for key in ("status", "from", "to"))
    if status is not None:
        if status not in STATUSES:
            raise Invalid("unknown status")
        clauses.append("status = ?")
        values.append(status)
    start = _date(first) if first is not None else None
    end = _date(last) if last is not None else None
    if start and end and start > end:
        raise Invalid("`from` is after `to`")
    if start:
        clauses.append("created_at >= ?")
        values.append(start.isoformat())
    if end:
        clauses.append("created_at < ?")
        values.append(_day_after(end).isoformat())
    return " AND ".join(clauses), values
