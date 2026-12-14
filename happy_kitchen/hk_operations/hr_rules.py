"""HR Phase 1 rules: Employment Ordinance (EO, Cap. 57) leave entitlements, MPF enrolment and
expiry reminders. Plain Python, no frappe (tests/test_hr_rules.py).

SOURCES: checked 2026-11-17 against the Labour Department "Concise Guide to the Employment Ordinance"
(labour.gov.hk/eng/public/wcp/ConciseGuide/, Dec 2025 version; chapter 4 leave and holidays, chapter 5
sickness allowance) and the MPFA pages (mpfa.org.hk, enrolment and contributions). Francisco signs
off. Review every January."""

from __future__ import annotations

import math
from datetime import date, timedelta

from happy_kitchen.hk_operations.team import annual_leave_days  # guide ch.4: 7 days yrs 1-2, +1 a year, 14 from yr 9 (confirmed)

MONTHLY = "Monthly"
HOURLY = "Hourly part-timer"
CONTRACT_TYPES = (MONTHLY, HOURLY)

# Sickness allowance, guide ch.5 (confirmed): 2 days per completed month in the first 12 months, 4 after,
# up to 120 at any one time, paid at four fifths of the average daily wages.
SICK_FIRST_YEAR_PER_MONTH = 2
SICK_AFTER_PER_MONTH = 4
SICK_CAP = 120
SICK_PAY_FRACTION = 0.8  # four fifths of the average daily wages

# Company annual leave for full-time staff (Francisco, 2026-12-01): 10 days a leave year, 1 April to
# 31 March, pro rata by calendar days from the start date, in whole days: a remainder over 0.25 rounds up.
# Up to 5 unused days carry into the next leave year.
# A full year is never less than the EO scale above. Leave can only be applied for up to what is earned
# by the first day of that leave.
FULL_TIME = "Full-time"
COMPANY_AL_DAYS = 10
AL_MIN_MONTHS = 3  # annual leave starts to count after 3 months of service
COMPANY_AL_CARRY_MAX = 5
LEAVE_YEAR_START_MONTH = 4

MATERNITY_DAYS = 98  # 14 weeks (guide ch.6; the guide text is garbled, so inferred)
PATERNITY_DAYS = 5  # 5 days: Francisco set this 2026-11-17 (the guide text was only seen as a summary)

MPF_WAIT_DAYS = 60  # MPFA: register within the first 60 calendar days (confirmed). If day 60 is a Saturday, public
# holiday or eMPF outage the deadline moves to the next working day; the reminder uses plain day 60.
# The employee has a 30-day contribution-free period (for the MPF sheet later).
SUBSTITUTE_HOLIDAY_DAYS = 60  # alternative holiday within 60 days before or after the SH (guide ch.4, confirmed);
# by agreement a substituted holiday may be any day within 30 days
SH_QUALIFY_MONTHS = 3  # holiday pay after 3 months on a continuous contract (guide ch.4, confirmed)
# Continuous contract (guide ch.1, from 18 Jan 2026): 4 weeks, and 17 hours a week or 68 hours in 4 weeks

REMIND_DAYS = 30  # expiry reminders start this many days ahead
MPF_REMIND_DAYS = 14


def full_years(joined: date, on: date) -> int:
	return (on.year - joined.year) - ((on.month, on.day) < (joined.month, joined.day))


def is_continuous(contract_type: str | None, continuous_status: str | None) -> bool:
	"""Monthly staff are on a continuous contract; part-timers only while the 468 watch says
	"Reached" (68 hours in 4 weeks)."""
	if contract_type == HOURLY:
		return continuous_status == "Reached"
	return True


def annual_leave_entitlement(joined: date, on: date, continuous: bool = True) -> int:
	return annual_leave_days(joined, on) if continuous else 0


def leave_year(on: date) -> tuple[date, date]:
	"""The company leave year (1 April to 31 March) that contains `on`."""
	y = on.year - (on.month < LEAVE_YEAR_START_MONTH)
	return date(y, LEAVE_YEAR_START_MONTH, 1), date(y + 1, LEAVE_YEAR_START_MONTH, 1) - timedelta(days=1)


def service_start(joined: date, original: date | None = None) -> date:
	"""Years of service count from the original starting day (staff taken over from the earlier
	business, whose service is honoured) when it is before the joining date."""
	return original if original and original < joined else joined


def round_days(days: float) -> int:
	"""Whole days; a remainder over 0.25 rounds up."""
	down = math.floor(round(days, 6))
	return down + 1 if round(days - down, 6) > 0.25 else down


def _pro_rata(joined: date, on: date, original: date | None = None) -> float:
	first, last = leave_year(on)
	start = max(first, joined)
	if on < start:
		return 0
	yearly = max(COMPANY_AL_DAYS, annual_leave_days(service_start(joined, original), last))
	return round(yearly * ((on - start).days + 1) / ((last - first).days + 1), 2)


def accrued_annual_leave(joined: date, on: date, original: date | None = None) -> float:
	"""A full-timer's annual leave earned in the leave year of `on`, from its start up to and including `on`:
	calendar-day pro rata in decimals (two places), and nothing until 3 months of service are done
	(Francisco's AL accrual sheet of 7 Dec 2026, which replaced the whole-day rounding of 1 Dec)."""
	if on < add_months(joined, AL_MIN_MONTHS):
		return 0
	return _pro_rata(joined, on, original)


def accrual_shortfall(joined: date, bookings: list[tuple[date, float]], new_from: date, original: date | None = None,
                      carried: float = 0):
	"""`bookings` = (first day, days) of all leave in one leave year, the new one included.
	Returns (date, earned, booked) for the first date from `new_from` on where more is booked than
	earned, else None. Later bookings are checked too, so an earlier one can't use up their days."""
	for day in sorted({d for d, _n in bookings if d >= new_from}):
		booked = sum(n for d, n in bookings if d <= day)
		earned = accrued_annual_leave(joined, day, original) + (carried or 0)
		if booked > earned + 1e-6:
			return day, earned, booked
	return None


def company_annual_leave(joined: date, on: date, original: date | None = None) -> tuple[date, date, float] | None:
	"""(from, to, days) of a full-timer's annual leave for the leave year containing `on`;
	None if they have not started yet."""
	if joined > on:
		return None
	first, last = leave_year(on)
	start = max(first, joined)
	return start, last, _pro_rata(joined, last, original)


def sick_days_per_month(joined: date, on: date) -> int:
	return SICK_FIRST_YEAR_PER_MONTH if full_years(joined, on) < 1 else SICK_AFTER_PER_MONTH


def month_completed(joined: date, on: date) -> bool:
	"""Called on the 1st of a month: was the whole previous calendar month worked? Sick days
	are earned per completed month, so a new starter gets the first ones after a full month."""
	prev_first = date(on.year - (on.month == 1), 12 if on.month == 1 else on.month - 1, 1)
	return joined <= prev_first


def sick_days_to_add(joined: date, on: date, balance: float, continuous: bool = True) -> float:
	"""Days to add on the 1st of a month: the monthly accrual, never taking the balance over the cap."""
	if not continuous or not month_completed(joined, on):
		return 0
	return max(0, min(sick_days_per_month(joined, on), SICK_CAP - balance))


def holiday_pay_qualifies(joined: date, on: date, continuous: bool = True) -> bool:
	"""Statutory holiday pay needs a continuous contract and 3 months of service before the holiday."""
	return continuous and on >= add_months(joined, SH_QUALIFY_MONTHS)


def add_months(d: date, months: int) -> date:
	m = d.month - 1 + months
	y, m = d.year + m // 12, m % 12 + 1
	last = [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
	return date(y, m, min(d.day, last))


def mpf_enrol_due(joined: date | None) -> date | None:
	return joined + timedelta(days=MPF_WAIT_DAYS) if joined else None


def substitute_deadline(holiday: date) -> date:
	return holiday + timedelta(days=SUBSTITUTE_HOLIDAY_DAYS)


def entitlements(contract_type: str | None, continuous_status: str | None, joined: date | None, on: date,
                 employment_type: str | None = None, original: date | None = None) -> list[str]:
	"""Plain-English lines for the Employee card (what applies today)."""
	if not joined:
		return []
	cont = is_continuous(contract_type, continuous_status)
	service = service_start(joined, original)
	company = company_annual_leave(joined, on, original) if employment_type == FULL_TIME else None
	company_line = (f"Annual leave: {company[2]:g} days from {company[0].isoformat()} to {company[1].isoformat()}"
	                if company else None)
	if not cont:
		if company_line:
			return [company_line, "Not on a continuous contract yet: no holiday pay or sick allowance until 68 hours in 4 weeks is reached"]
		return ["Not on a continuous contract yet: no holiday pay, annual leave or sick allowance until 68 hours in 4 weeks is reached"]
	out = []
	al = annual_leave_days(service, on)
	out.append(company_line or (f"Annual leave: {al} days a year" if al else "Annual leave: starts after 12 months of service"))
	out.append(f"Sick days earned: {sick_days_per_month(service, on)} a month (up to {SICK_CAP})")
	out.append("Statutory holiday pay: yes" if holiday_pay_qualifies(service, on) else
	           f"Statutory holiday pay: from {add_months(service, SH_QUALIFY_MONTHS).isoformat()}")
	return out


def reminders(emp: dict, today: date) -> list[dict]:
	"""Things due soon for one employee. `emp` keys: name, joined, cert_expiry, visa_expiry,
	probation_end, mpf_member_no, mpf_exempt (all optional dates are `date` or None).
	Each result: kind, label, due, days (negative = overdue)."""
	out = []

	def add(kind, label, due, window):
		if due is None:
			return
		days = (due - today).days
		if days <= window:
			out.append({"kind": kind, "label": label, "due": due, "days": days})

	add("cert", "Food-handler certificate expires", emp.get("cert_expiry"), REMIND_DAYS)
	add("visa", "Visa / work permit expires", emp.get("visa_expiry"), REMIND_DAYS)
	add("probation", "Probation ends", emp.get("probation_end"), REMIND_DAYS)
	if not emp.get("mpf_member_no") and not emp.get("mpf_exempt"):
		add("mpf", "MPF enrolment due", mpf_enrol_due(emp.get("joined")), MPF_REMIND_DAYS)
	return sorted(out, key=lambda r: r["days"])
