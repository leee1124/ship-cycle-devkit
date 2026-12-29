"""Requests to services. `handle` returns (status, body) and never lets an internal message out."""
import logging

from app import catalog, notes, orders, paging, refunds, reports, teams, users
from app.errors import Forbidden, Invalid, NotFound

log = logging.getLogger(__name__)


def _list_orders(conn, user_id, p):
    limit, offset = paging.window(int(p.get("page", 1)), int(p.get("size", 20)))
    items, total = orders.list_orders(conn, user_id, limit, offset)
    return {"items": items, "total": total}


def _list_products(conn, user_id, p):
    return {"items": catalog.list_products(conn, *paging.window(int(p.get("page", 1)), int(p.get("size", 20))))}


ROUTES = {
    "POST /orders": lambda c, u, p: orders.create_order(c, u, p["items"]),
    "GET /orders": _list_orders,
    "GET /order": lambda c, u, p: orders.get_order(c, u, int(p["order_id"])),
    "POST /refunds": lambda c, u, p: refunds.refund_order(c, u, int(p["order_id"])),
    "POST /products": lambda c, u, p: catalog.add_product(c, u, p["title"], int(p["unit_cents"])),
    "GET /products": _list_products,
    "GET /reports/month": lambda c, u, p: reports.month_summary(c, u, p["month"]),
    "GET /statement": lambda c, u, p: reports.statement(c, u, p["month"]),
    "POST /invites": lambda c, u, p: teams.create_invite(c, u, int(p["team_id"]), p["email"]),
    "GET /invites": lambda c, u, p: teams.list_invites(c, u, int(p["team_id"])),
    "POST /invites/accept": lambda c, u, p: teams.accept_invite(c, u, str(p["token"])),
    "POST /project/notes": lambda c, u, p: notes.save_notes(c, u, int(p["project_id"]), p["notes"], p["version"]),
    "GET /project/history": lambda c, u, p: {"items": notes.history(c, u, int(p["project_id"]))},
    "GET /project": lambda c, u, p: teams.get_project(c, u, int(p["project_id"])),
}
PUBLIC = {
    "POST /register": lambda c, p: {"id": users.register(c, p["email"], p["name"], p["password"])},
    "POST /sign-in": lambda c, p: {"user_id": users.sign_in(c, p["email"], p["password"])},
}


def handle(conn, route, user_id=None, params=None):
    try:
        if route in PUBLIC:
            return 200, PUBLIC[route](conn, params or {})
        if route not in ROUTES:
            return 404, {"error": "not found"}
        if user_id is None:
            return 401, {"error": "sign in first"}
        return 200, ROUTES[route](conn, user_id, params or {})
    except (Invalid, KeyError, TypeError, ValueError):
        return 400, {"error": "request not acceptable"}
    except Forbidden:
        return 403, {"error": "not allowed"}
    except NotFound:
        return 404, {"error": "not found"}
    except Exception:
        log.exception("unhandled error in %s", route)
        return 500, {"error": "request failed"}
