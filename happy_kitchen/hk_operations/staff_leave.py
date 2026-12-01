"""Rules of the Staff Leave page (balances per person, as of today). Plain Python, no frappe
(tests/test_staff_leave.py)."""

from __future__ import annotations

from datetime import date

from happy_kitchen.hk_operations import hr_rules as r

FULL_TIME_GROUP = "ft"
PART_TIME_GROUP = "pt"
INACTIVE_GROUP = "inactive"


def group_of(status: str | None, employment_type: str | None, continuous_status: str | None) -> str | None:
	"""ft: active full-timers. pt: other active staff who reached the continuous contract (68 hours in
	4 weeks, the old "418"). inactive: not Active. None: other active staff (shown under All only)."""
	if status != "Active":
		return INACTIVE_GROUP
	if employment_type == r.FULL_TIME:
		return FULL_TIME_GROUP
	return PART_TIME_GROUP if continuous_status == "Reached" else None


def sh_left(holidays: list[date], joined: date, today: date, adjustment: float = 0) -> float:
	"""Statutory holidays still to come this leave year, with everything up to today taken as used
	(Francisco, 2026-12-01), plus the manager's manual correction."""
	_first, last = r.leave_year(today)
	upcoming = sum(1 for d in holidays if today < d <= last and d >= joined)
	return max(0, upcoming + (adjustment or 0))


def new_allocation(current_new: float, current_balance: float, wanted_balance: float) -> float:
	"""The allocation's "new leaves" figure that makes the balance equal `wanted_balance`."""
	value = round(current_new + wanted_balance - current_balance, 3)
	if wanted_balance < 0 or value < 0:
		raise ValueError("balance too low")
	return value
