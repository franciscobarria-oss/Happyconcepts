"""Rules of the daily HR overview (pure Python, no frappe; tests/test_hr_daily.py).

Attendance state of one scheduled person today:
  upcoming  no clock-in yet, and the shift started less than the grace ago
  missing   no clock-in recorded and the grace has passed. For a person to REVIEW: it is not an absence,
            a deduction or a disciplinary finding, and nothing is recorded because of it
  in        clocked in, not out yet
  done      clocked in and out
"Off" means not scheduled: it is not absence and not approved leave."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

GRACE_MIN = 10  # the grace the old HR Today used; the owner has not set a cutoff yet
WINDOW_BEFORE = timedelta(hours=2)  # a clock-in this long before the shift still counts for it
WINDOW_AFTER = timedelta(hours=2)
UPCOMING, MISSING, IN, DONE = "upcoming", "missing", "in", "done"


def as_time(value) -> time:
	"""A Time field arrives as a timedelta from the database and as 'HH:MM[:SS]' from a file."""
	if isinstance(value, time):
		return value
	if isinstance(value, timedelta):
		secs = int(value.total_seconds())
		return time(secs // 3600 % 24, secs // 60 % 60, secs % 60)
	parts = [int(p) for p in str(value).split(":")]
	return time(*(parts + [0, 0])[:3])


def shift_window(day: date, start, end) -> tuple[datetime, datetime]:
	"""Start and end of a shift that starts on `day`; an end at or before the start is the next day."""
	s = datetime.combine(day, as_time(start))
	e = datetime.combine(day, as_time(end))
	return (s, e + timedelta(days=1)) if e <= s else (s, e)


def shift_hours(start, end) -> float:
	s, e = shift_window(date(2000, 1, 1), start, end)
	return round((e - s).total_seconds() / 3600, 2)


def attendance_state(start: datetime, end: datetime, logs: list[tuple[str, datetime]], now: datetime,
                     grace_min: int = GRACE_MIN) -> dict:
	"""`logs` are (IN|OUT, time) pairs of one person, any order."""
	mine = sorted((t, k) for k, t in logs if start - WINDOW_BEFORE <= t <= end + WINDOW_AFTER)
	first_in = next((t for t, k in mine if k == "IN"), None)
	if first_in:
		out = next((t for t, k in mine if k == "OUT" and t > first_in), None)
		return {"state": DONE if out else IN, "in_time": first_in, "out_time": out, "minutes_late": 0}
	if now >= start + timedelta(minutes=grace_min):
		return {"state": MISSING, "in_time": None, "out_time": None,
		        "minutes_late": int((now - start).total_seconds() // 60)}
	return {"state": UPCOMING, "in_time": None, "out_time": None, "minutes_late": 0}


def order_rows(rows: list[dict]) -> list[dict]:
	"""People to review first, then by shift start and name."""
	return sorted(rows, key=lambda r: (r["state"] != MISSING, r["start"], r["name"].lower()))


def counts(rows: list[dict]) -> dict:
	return {"scheduled": len(rows),
	        "clocked_in": sum(r["state"] in (IN, DONE) for r in rows),
	        "missing": sum(r["state"] == MISSING for r in rows)}


def days_in(first: date, last: date, a: date, b: date) -> int:
	"""Days of [a, b] that fall inside [first, last]."""
	lo, hi = max(first, a), min(last, b)
	return max(0, (hi - lo).days + 1)
