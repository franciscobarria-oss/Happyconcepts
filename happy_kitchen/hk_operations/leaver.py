"""What is owed when someone leaves: plain Python, no frappe (tests/test_leaver.py).

Rules (Francisco, 2026-12-01 and 2026-12-14): annual leave is the company rule (leave year 1 April to
31 March, 10 days, calendar-day pro rata, whole days) up to the last day, plus carried days, less what
was taken. Statutory holidays up to the last day count as taken; only a manager's manual correction
can leave some owed. The final salary is the pay sheet's own figure for the last month (pro rata by
calendar days, overtime, MPF), earlier months are taken as paid. Money for leave days is an estimate
at the daily wage for HR and the payroll provider to confirm; nothing is posted."""

from __future__ import annotations

from happy_kitchen.hk_operations.pay_sheet import flt, money


def daily_wage(monthly_base=0, hourly_rate=0, hours_per_day=8) -> float:
	if flt(monthly_base) > 0:
		return money(flt(monthly_base) * 12 / 365)
	if flt(hourly_rate) > 0:
		return money(flt(hourly_rate) * (flt(hours_per_day) or 8))
	return 0.0


def settle(al_earned, al_carried, al_taken, sh_owed, wage, salary_net, salary_rows=None) -> dict:
	al = round(flt(al_earned) + flt(al_carried) - flt(al_taken), 2)
	sh = max(0.0, flt(sh_owed))
	lines = [
		{"item": "Annual leave", "days": al, "amount": money(max(al, 0) * wage) if wage else None,
		 "note": f"{flt(al_earned):g} earned to the last day + {flt(al_carried):g} carried - {flt(al_taken):g} taken"
		         + (" (negative: more taken than earned)" if al < 0 else "")},
		{"item": "Statutory holidays", "days": sh, "amount": money(sh * wage) if wage else None,
		 "note": "Up to the last day counted as taken; only a manual correction is owed"},
	]
	leave_money = sum(l["amount"] or 0 for l in lines)
	return {"lines": lines, "daily_wage": wage or None, "salary_net": money(salary_net),
	        "salary_rows": salary_rows or [],
	        "leave_estimate": money(leave_money) if wage else None,
	        "total_estimate": money(leave_money + flt(salary_net)) if wage else money(salary_net)}
