from datetime import date, timedelta
from flask import current_app

def _parse_holidays():
    holidays = set()
    for ds in current_app.config.get("HOLIDAYS", []):
        try:
            y,m,d = map(int, ds.split("-"))
            holidays.add(date(y,m,d))
        except Exception:
            continue
    return holidays

def workdays_between(start: date, end: date) -> int:
    if end < start:
        start, end = end, start
    total = 0
    day = start
    holidays = _parse_holidays()
    while day <= end:
        if day.weekday() < 5 and day not in holidays:
            total += 1
        day += timedelta(days=1)
    return total
