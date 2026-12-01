"""Pure rules for the Leave Entitlements page (hk_operations/page/leave_entitlements): who is in each
filter, statutory-holiday counts for the leave year. No frappe (tests/test_leave_overview.py)."""

from __future__ import annotations

from datetime import date

FILTERS = ["Full-time", "Part-time (468 reached)", "Active - all", "Inactive"]
FULL_TIME = "Full-time"
REACHED = "Reached"


def in_filter(which: str, status: str | None, employment_type: str | None, hourly: bool,
              continuous_status: str | None) -> bool:
	"""`which` is one of FILTERS. Inactive = any employee whose status is not Active."""
	active = status == "Active"
	if which == "Inactive":
		return not active
	if not active:
		return False
	if which == "Full-time":
		return employment_type == FULL_TIME
	if which == "Part-time (468 reached)":
		return employment_type != FULL_TIME and hourly and continuous_status == REACHED
	return True


def statutory_holidays(holidays: dict[str, str], start: date, end: date, joined: date | None = None) -> list[str]:
	"""ISO dates of statutory holidays from the later of `start` and the joining date up to `end`."""
	first = max(start, joined) if joined else start
	return sorted(d for d in holidays if first <= date.fromisoformat(d) <= end)


def sh_counts(holidays: dict[str, str], year_start: date, year_end: date, joined: date | None, today: date,
              taken_override: float | None = None) -> dict:
	"""Statutory holidays in the leave year: `entitled` (from the start date to the year end), `passed`
	(up to today) and `taken`. Taken is the typed-in figure when there is one, else assumed to be every
	holiday that has passed (Francisco, 2026-12-01: all SH taken up to date)."""
	entitled = statutory_holidays(holidays, year_start, year_end, joined)
	passed = [d for d in entitled if date.fromisoformat(d) <= today]
	taken = float(taken_override) if taken_override is not None else float(len(passed))
	return {"entitled": len(entitled), "passed": len(passed), "taken": taken,
	        "balance": len(entitled) - taken}


def valid_amount(value) -> float:
	"""A typed-in number of days: 0 or more, whole or half days (or two decimals), at most 365."""
	v = round(float(value), 2)
	if v < 0 or v > 365:
		raise ValueError("Days must be between 0 and 365")
	return v
