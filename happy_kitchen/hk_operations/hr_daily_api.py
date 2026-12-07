"""Server side of the daily HR overview and the roster page. Rules: hr_daily.py. HR roles only: the labour
costs and the clock-in exceptions are not for every user, and the check is made here, not in the browser."""

import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime

from happy_kitchen.hk_operations import hr_daily as rules
from happy_kitchen.hk_operations.team import MANAGER_ROLES
from happy_kitchen.setup.block_files import read_block

HR_ROLES = set(MANAGER_ROLES) | {"HR User"}
LIMIT = 30


def _require():
	if not HR_ROLES & set(frappe.get_roles()):
		frappe.throw(_("Only HR can open this."), frappe.PermissionError)


def _monday(day):
	return add_days(day, -day.weekday())


@frappe.whitelist()
def overview() -> dict:
	_require()
	now = now_datetime()
	today = now.date()
	week_start = _monday(today)
	week_end = add_days(week_start, 6)
	emps = {e.name: e for e in frappe.get_all(
		"Employee", filters={"status": "Active"},
		fields=["name", "employee_name", "hk_short_name", "department", "hk_hourly_cost", "hk_cert_expiry"], limit=500)}
	shift_types = {s.name: s for s in frappe.get_all("Shift Type", fields=["name", "start_time", "end_time"])}
	assigns = frappe.get_all(
		"Shift Assignment", filters={"docstatus": 1, "status": "Active", "start_date": ["<=", week_end]},
		fields=["employee", "shift_type", "start_date", "end_date"], limit=3000)
	assigns = [a for a in assigns if getdate(a.end_date or a.start_date) >= week_start]
	on_leave = {l.employee for l in frappe.get_all("Leave Application", filters={
		"docstatus": 1, "status": "Approved", "from_date": ["<=", today], "to_date": [">=", today]},
		fields=["employee"], limit=500)}
	logs = {}
	for c in frappe.get_all("Employee Checkin", filters={"time": [">=", add_days(today, -1)]},
	                        fields=["employee", "log_type", "time"], order_by="time asc", limit=3000):
		logs.setdefault(c.employee, []).append((c.log_type, c.time))

	roster, hours_today, cost_today, cost_week = [], 0, 0, 0
	seen = set()
	for a in sorted(assigns, key=lambda a: (a.start_date, a.shift_type)):
		e, st = emps.get(a.employee), shift_types.get(a.shift_type)
		if not e or not st:
			continue
		first, last = getdate(a.start_date), getdate(a.end_date or a.start_date)
		hrs = rules.shift_hours(st.start_time, st.end_time)
		cost_week += rules.days_in(week_start, week_end, first, last) * hrs * (e.hk_hourly_cost or 0)
		if first <= today <= last and a.employee not in on_leave and a.employee not in seen:
			seen.add(a.employee)
			start, end = rules.shift_window(today, st.start_time, st.end_time)
			state = rules.attendance_state(start, end, logs.get(a.employee, []), now)
			hours_today += hrs
			cost_today += hrs * (e.hk_hourly_cost or 0)
			roster.append({"employee": a.employee, "name": e.hk_short_name or e.employee_name, "full_name": e.employee_name,
			               "department": e.department, "shift": a.shift_type, "start": start, "end": end,
			               "state": state["state"], "in_time": state["in_time"], "out_time": state["out_time"],
			               "minutes_late": state["minutes_late"]})
	roster = rules.order_rows(roster)
	n = rules.counts(roster)
	short = lambda emp: (emps[emp].hk_short_name or emps[emp].employee_name) if emp in emps else emp  # noqa: E731
	leave = [{**l, "name_short": short(l.employee)} for l in frappe.get_all(
		"Leave Application", filters={"docstatus": 0, "status": "Open"}, order_by="from_date asc", limit=LIMIT,
		fields=["name", "employee", "leave_type", "from_date", "to_date", "total_leave_days"])]
	overtime = [{**o, "name_short": short(o.employee)} for o in frappe.get_all(
		"Overtime Entry", filters={"docstatus": 0}, order_by="date asc", limit=LIMIT,
		fields=["name", "employee", "date", "hours"])]
	soon = add_days(today, 30)
	certs = [{"employee": e.name, "name_short": short(e.name), "expiry": e.hk_cert_expiry,
	          "days": (getdate(e.hk_cert_expiry) - today).days} for e in emps.values()
	         if e.hk_cert_expiry and getdate(e.hk_cert_expiry) <= getdate(soon)]
	scheduled = {r["employee"] for r in roster}
	return {
		"now": now, "today": today, "week_start": week_start, "week_end": week_end,
		"counts": {"active": len(emps), "scheduled": n["scheduled"], "clocked_in": n["clocked_in"],
		           "missing": n["missing"], "on_leave": len(on_leave & set(emps)),
		           "not_scheduled": len(set(emps) - scheduled - on_leave),
		           "attention": len(leave) + len(overtime) + len(certs)},
		"roster": roster, "leave": leave, "overtime": overtime, "certs": certs,
		"costs": {"hours_today": hours_today, "today": cost_today, "week": cost_week},
		"grace_min": rules.GRACE_MIN,
	}


@frappe.whitelist()
def roster_block() -> dict:
	"""The roster block's files, for the Roster page (one source: blocks/team_roster.*)."""
	_require()
	return read_block("team_roster")
