"""HR Phase 1 server side: Employee card fields, daily leave accrual (annual leave by years of
service, sick days by month), Today "Waiting on you" lines. Full-time staff get the company annual leave (April to March). Rules: hr_rules.py."""

import frappe
from frappe import _
from frappe.utils import add_days, add_years, get_first_day, get_last_day, getdate, nowdate

from happy_kitchen.hk_operations import hr_rules as rules
from happy_kitchen.hk_operations.team import ANNUAL_LEAVE, MANAGER_ROLES

SICK = "Sick Leave"


def employee_validate(doc, method=None):
	"""Worked-out fields on the Employee card."""
	joined = getdate(doc.date_of_joining) if doc.date_of_joining else None
	original = _original(doc)
	if original and joined and original > joined:
		frappe.throw(_("Original Starting Day cannot be after the Date of Joining."))
	doc.hk_mpf_enrol_due = rules.mpf_enrol_due(joined)
	if not doc.get("hk_contract_type") and (doc.get("hk_monthly_base") or doc.get("hk_hourly_rate")):
		doc.hk_contract_type = rules.MONTHLY if doc.get("hk_monthly_base") else rules.HOURLY
	doc.hk_entitlements = "\n".join(
		rules.entitlements(doc.get("hk_contract_type"), doc.get("hk_continuous_status"), joined, getdate(nowdate()),
		                   doc.get("employment_type"), original))


def carried_annual_leave(employee, on) -> float:
	"""Days carried into the annual leave allocation that covers `on`."""
	return frappe.db.get_value("Leave Allocation", {"employee": employee, "leave_type": ANNUAL_LEAVE, "docstatus": 1,
	                                                "from_date": ["<=", on], "to_date": [">=", on]}, "unused_leaves") or 0


def leave_application_validate(doc, method=None):
	"""Full-time annual leave: no more than is earned by the first day of the leave (hooks.py)."""
	if doc.leave_type != ANNUAL_LEAVE or doc.status in ("Rejected", "Cancelled"):
		return
	emp = frappe.db.get_value("Employee", doc.employee, ["employment_type", "date_of_joining",
	                                                     "hk_original_start_date"], as_dict=True)
	if not emp or emp.employment_type != rules.FULL_TIME or not emp.date_of_joining:
		return
	start = getdate(doc.from_date)
	others = frappe.get_all("Leave Application", filters={
		"employee": doc.employee, "leave_type": ANNUAL_LEAVE, "name": ["!=", doc.name or ""],
		"docstatus": ["<", 2], "status": ["not in", ["Rejected", "Cancelled"]],
		"from_date": ["between", list(rules.leave_year(start))]}, fields=["from_date", "total_leave_days"])
	bookings = [(getdate(a.from_date), a.total_leave_days) for a in others] + [(start, doc.total_leave_days)]
	short = rules.accrual_shortfall(getdate(emp.date_of_joining), bookings, start, _original(emp),
	                                carried_annual_leave(doc.employee, start))
	if short:
		frappe.throw(_("Not enough annual leave earned: by {0} the total is {1} days, but {2} days would be booked.").format(
			frappe.format(short[0], "Date"), f"{short[1]:g}", f"{short[2]:g}"))


def _original(e):
	return getdate(e.get("hk_original_start_date")) if e.get("hk_original_start_date") else None


def _staff():
	return frappe.get_all("Employee", filters={"status": "Active"},
	                      fields=["name", "date_of_joining", "hk_contract_type", "hk_continuous_status", "company", "employment_type",
	                              "hk_original_start_date"])


def _continuous(e) -> bool:
	return rules.is_continuous(e.hk_contract_type, e.hk_continuous_status)


def _allocate(employee, leave_type, days, start, end, note, carry_forward=0):
	if days <= 0 or not frappe.db.exists("Leave Type", leave_type):
		return None
	if frappe.db.exists("Leave Allocation", {"employee": employee, "leave_type": leave_type, "from_date": start,
	                                         "docstatus": ["<", 2]}):
		return None
	doc = frappe.get_doc({"doctype": "Leave Allocation", "employee": employee, "leave_type": leave_type,
	                      "from_date": start, "to_date": end, "new_leaves_allocated": days,
	                      "carry_forward": 1 if leave_type == SICK else carry_forward, "description": note})
	doc.insert(ignore_permissions=True)
	doc.submit()
	return doc.name


def _has_annual_leave(employee, start, end) -> bool:
	"""Any annual leave already covering part of the period (HRMS refuses overlaps)."""
	return bool(frappe.db.exists("Leave Allocation", {"employee": employee, "leave_type": ANNUAL_LEAVE,
	                                                  "docstatus": ["<", 2], "from_date": ["<=", end],
	                                                  "to_date": [">=", start]}))


def _annual_leave(e, joined, on):
	if e.employment_type == rules.FULL_TIME:
		period = rules.company_annual_leave(joined, on, _original(e))
		if not period:
			return None
		start, end, days = period
		note = "Company annual leave: 10 days, April to March, pro rata"
	else:
		service = rules.service_start(joined, _original(e))
		years = rules.full_years(service, on)
		if not _continuous(e) or years < 1:
			return None
		start, end = add_years(service, years), add_days(add_years(service, years + 1), -1)
		if start < joined:
			return None  # that leave year began before the new contract: enter it by hand
		days = rules.annual_leave_entitlement(service, on)
		note = "Employment Ordinance annual leave"
	if _has_annual_leave(e.name, start, end):
		return None
	# company annual leave carries unused days (the Leave Type caps them at COMPANY_AL_CARRY_MAX)
	return _allocate(e.name, ANNUAL_LEAVE, days, start, end, note,
	                 carry_forward=1 if e.employment_type == rules.FULL_TIME else 0)


def _sick_leave(e, joined, on):
	first = get_first_day(on)
	if not _continuous(e) or joined > on:
		return None
	return _allocate(e.name, SICK, rules.sick_days_to_add(rules.service_start(joined, _original(e)), on, _sick_balance(e.name, add_days(first, -1))), first,
	                 get_last_day(on), "Employment Ordinance sickness days")


def allocate_leave(on=None) -> list[str]:
	"""Idempotent. Annual leave: full-time staff per company leave year, others on each service
	anniversary (EO scale, continuous contract only). Sick days once a month, topped up to the cap,
	continuous contract only. One failed allocation is logged and does not stop the others."""
	on = getdate(on or nowdate())
	made = []
	for e in _staff():
		if not e.date_of_joining:
			continue
		joined = getdate(e.date_of_joining)
		for allocate in (_annual_leave, _sick_leave):
			frappe.db.savepoint("hk_leave")
			try:
				n = allocate(e, joined, on)
			except Exception:
				frappe.db.rollback(save_point="hk_leave")
				frappe.log_error(title=f"Leave allocation failed: {e.name}")
				continue
			if n:
				made.append(n)
	return made


def _sick_balance(employee, on) -> float:
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	return get_leave_balance_on(employee, SICK, on) or 0


def scheduled_allocation():
	"""Daily (hooks.py)."""
	allocate_leave()
	frappe.db.commit()


def reminder_rows() -> list[dict]:
	today = getdate(nowdate())
	out = []
	for e in frappe.get_all("Employee", filters={"status": "Active"},
	                        fields=["name", "employee_name", "hk_short_name", "date_of_joining", "hk_cert_expiry",
	                                "hk_visa_expiry", "hk_probation_end", "hk_mpf_member_no"]):
		d = lambda v: getdate(v) if v else None  # noqa: E731
		for r in rules.reminders({"joined": d(e.date_of_joining), "cert_expiry": d(e.hk_cert_expiry),
		                          "visa_expiry": d(e.hk_visa_expiry), "probation_end": d(e.hk_probation_end),
		                          "mpf_member_no": e.hk_mpf_member_no}, today):
			out.append({**r, "employee": e.name, "name": e.hk_short_name or e.employee_name})
	return out


def waiting_lines() -> list[dict]:
	"""Today > Waiting on you: leave to approve and HR reminders."""
	roles = set(frappe.get_roles())
	out = []
	if roles & (set(MANAGER_ROLES) | {"Leave Approver"}):
		n = frappe.db.count("Leave Application", {"status": "Open", "docstatus": 0})
		if n:
			out.append({"label": _("Leave to approve"), "detail": _("{0} applications").format(n),
			            "route": "List/Leave Application?status=Open", "tone": "info"})
	if roles & set(MANAGER_ROLES):
		for r in reminder_rows():
			when = _("overdue") if r["days"] < 0 else _("in {0} days").format(r["days"])
			out.append({"label": f"{_(r['label'])}: {r['name']}", "detail": f"{r['due']} ({when})",
			            "route": f"Form/Employee/{r['employee']}", "tone": "warning" if r["days"] <= 7 else "info"})
	return out
