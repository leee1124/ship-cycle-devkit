"""A month, as the range its timestamps fall in."""
import re

from app.errors import Invalid

MONTH = re.compile(r"([12][0-9]{3})-(0[1-9]|1[0-2])")


def bounds(month):
    """The first day of `YYYY-MM` and the first day after it."""
    match = MONTH.fullmatch(month)
    if match is None:
        raise Invalid("month must be YYYY-MM")
    year, number = int(match[1]), int(match[2])
    after = f"{year + 1}-01-01" if number == 12 else f"{year}-{number + 1:02d}-01"
    return f"{month}-01", after
