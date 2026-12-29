"""Page numbers to LIMIT and OFFSET."""
from app.errors import Invalid

MAX_SIZE = 100


def window(page, size):
    if page < 1 or not 1 <= size <= MAX_SIZE:
        raise Invalid("page or size out of range")
    return size, (page - 1) * size


def page_count(total, size):
    return total // size + 1 if total else 0
