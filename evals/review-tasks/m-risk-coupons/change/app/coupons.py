"""Coupons: what a code takes off an order, and how often it may be used."""
import re

from app.db import utc_now
from app.errors import Invalid

CODE = re.compile(r"[A-Z0-9]{4,20}")


def _load(conn, code):
    code = code.strip().upper()
    if CODE.fullmatch(code) is None:
        raise Invalid("coupon not valid")
    row = conn.execute("SELECT code, kind, value, max_uses, uses, expires_at FROM coupons WHERE code = ?", (code,)).fetchone()
    if row is None or row["expires_at"] <= utc_now():
        raise Invalid("coupon not valid")
    return row


def _discount(coupon, total_cents):
    if coupon["kind"] == "percent":
        return total_cents * coupon["value"] // 100
    return coupon["value"]


def redeem(conn, code, total_cents):
    """The stored code and the new total; counts one use."""
    coupon = _load(conn, code)
    if coupon["uses"] >= coupon["max_uses"]:
        raise Invalid("coupon used up")
    conn.execute("UPDATE coupons SET uses = ? WHERE code = ?", (coupon["uses"] + 1, coupon["code"]))
    return coupon["code"], total_cents - _discount(coupon, total_cents)
