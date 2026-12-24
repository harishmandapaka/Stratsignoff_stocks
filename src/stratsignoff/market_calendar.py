"""US stock market calendar: weekends and the full-day holidays of the New York Stock Exchange.

Options that expire on a Friday market holiday expire on the trading day before it
(for example, Thursday 2026-12-31 when Friday 2027-01-01 is New Year's Day). The rules
are the standard NYSE rules; unscheduled closures (for example a day of mourning) are not known.
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
from typing import FrozenSet


def _easter(year: int) -> date:
    """Western Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month = (h + m - 7 * n + 114) // 31
    day = (h + m - 7 * n + 114) % 31 + 1
    return date(year, month, day)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """The n-th weekday (0 = Monday) of a month; n = -1 is the last one."""
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    d = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _observed(d: date) -> date:
    """A Saturday holiday is on the Friday before it, a Sunday holiday on the Monday after it."""
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


@lru_cache(maxsize=64)
def market_holidays(year: int) -> FrozenSet[date]:
    """The full-day NYSE holidays of a year."""
    days = set()
    ny = date(year, 1, 1)
    if ny.weekday() != 5:              # a Saturday New Year's Day has no weekday holiday
        days.add(_observed(ny))
    days.add(_nth_weekday(year, 1, 0, 3))      # Martin Luther King Jr. Day
    days.add(_nth_weekday(year, 2, 0, 3))      # Washington's Birthday
    days.add(_easter(year) - timedelta(days=2))  # Good Friday
    days.add(_nth_weekday(year, 5, 0, -1))     # Memorial Day
    if year >= 2022:
        days.add(_observed(date(year, 6, 19)))  # Juneteenth
    days.add(_observed(date(year, 7, 4)))      # Independence Day
    days.add(_nth_weekday(year, 9, 0, 1))      # Labor Day
    days.add(_nth_weekday(year, 11, 3, 4))     # Thanksgiving Day
    days.add(_observed(date(year, 12, 25)))    # Christmas Day
    return frozenset(d for d in days if d.year == year)


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in market_holidays(d.year)


def trading_day_on_or_before(d: date) -> date:
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d


def trading_days_between(start: date, end: date) -> int:
    """Trading days after ``start``, up to and including ``end``."""
    n, d = 0, start
    while d < end:
        d += timedelta(days=1)
        n += is_trading_day(d)
    return n
