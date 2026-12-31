"""Cents as text."""


def text(cents):
    """`12.50` for 1250."""
    return f"{cents // 100}.{cents % 100:02d}"
