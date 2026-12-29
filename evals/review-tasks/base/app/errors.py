"""Errors a service may raise. The API turns each into a status and a safe message."""


class Invalid(Exception):
    """The request is not acceptable (400)."""


class Forbidden(Exception):
    """The user may not do this (403)."""


class NotFound(Exception):
    """No such thing, or not visible to this user (404)."""
