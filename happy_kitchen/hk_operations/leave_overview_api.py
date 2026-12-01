"""Leave Entitlements page: one row per employee with annual leave, statutory holidays, sick leave and the
other leave types, from the real Leave Allocation / Leave Application records, and a manual edit
(HR Manager / System Manager only). Pure rules: leave_overview.py."""

import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from happy_kitchen.hk_operations import hr_rules, leave_overview as lo
from happy_kitchen.hk_operations.team import ANNUAL_LEAVE, HOLIDAYS, MANAGER_ROLES

SICK = "Sick Leave"
SH_FIELD = "hk_sh_taken"  # Data field: blank = assume every holiday that has passed was taken


def _need_manager():
	if not set(frappe.get_roles()) & set(MANAGER_ROLES):
		frappe.throw(_("Only HR Manager or System Manager can use this page."), frappe.PermissionError)


def _balance(employee, leave_type, on):
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	return get_leave_balance_on(employee, leave_type, on) or 0


def _current_allocation(employee, leave_type, on):
	rows = frappe.get_all("Leave Allocation", filters={"employee": employee, "leave_type": leave_type, "docstatus": 1,
	                                                   "from_date": ["<=", on], "to_date": [">=", on]},
	                      fields=["name", "from_date", "to_date", "new_leaves_allocated", "total_leaves_allocated"],
	                      order_by="from_date desc")
	return rows[0] if rows else None


def _leave_types():
	return [t.name for t in frappe.get_all("Leave Type", fields=["name"], order_by="name")
	        if t.name not in (ANNUAL_LEAVE, SICK)]


@frappe.whitelist()
def rows(which: str = "Full-time"):
	_need_manager()
	if which not in lo.FILTERS:
		frappe.throw(_("Unknown filter"))
	today = getdate(nowdate())
	ys, ye = hr_rules.leave_year(today)
	others = _leave_types()
	out = []
	for e in frappe.get_all("Employee", fields=[
			"name", "employee_name", "hk_short_name", "status", "employment_type", "date_of_joining",
			"hk_original_start_date", "hk_hourly_rate", "hk_monthly_base", "hk_continuous_status", SH_FIELD,
			"relieving_date"], order_by="employee_name"):
		hourly = bool(e.hk_hourly_rate) and not e.hk_monthly_base
		if not lo.in_filter(which, e.status, e.employment_type, hourly, e.hk_continuous_status):
			continue
		joined = getdate(e.date_of_joining) if e.date_of_joining else None
		taken = e.get(SH_FIELD)
		sh = lo.sh_counts(HOLIDAYS, ys, ye, joined, today, float(taken) if taken not in (None, "") else None)
		al = _current_allocation(e.name, ANNUAL_LEAVE, today)
		sl = _current_allocation(e.name, SICK, today)
		extra = {}
		for t in others:
			a = _current_allocation(e.name, t, today)
			if a:
				extra[t] = {"allocated": a.total_leaves_allocated, "balance": _balance(e.name, t, today)}
		out.append({
			"employee": e.name, "name": e.hk_short_name or e.employee_name, "status": e.status,
			"employment_type": e.employment_type or "", "start": str(e.date_of_joining or ""),
			"original_start": str(e.hk_original_start_date or ""), "left": str(e.relieving_date or ""),
			"al": {"allocated": al.total_leaves_allocated if al else 0, "balance": _balance(e.name, ANNUAL_LEAVE, today),
			       "to": str(al.to_date) if al else ""},
			"sl": {"allocated": sl.total_leaves_allocated if sl else 0, "balance": _balance(e.name, SICK, today)},
			"sh": sh, "other": extra})
	return {"rows": out, "filters": lo.FILTERS, "year": [str(ys), str(ye)], "today": str(today),
	        "other_types": others}


def _adjust(employee, leave_type, target, reason, today):
	"""Make the balance `target` by replacing the current allocation with one of the changed size."""
	target = lo.valid_amount(target)
	cur = _current_allocation(employee, leave_type, today)
	balance = _balance(employee, leave_type, today)
	if not cur:
		ys, ye = hr_rules.leave_year(today)
		start, end, new = ys, ye, target
	else:
		start, end = cur.from_date, cur.to_date
		new = round(float(cur.new_leaves_allocated) + (target - float(balance)), 2)
		if new < 0:
			frappe.throw(_("{0} cannot go below what has already been taken.").format(_(leave_type)))
		frappe.get_doc("Leave Allocation", cur.name).cancel()
	doc = frappe.get_doc({"doctype": "Leave Allocation", "employee": employee, "leave_type": leave_type,
	                      "from_date": start, "to_date": end, "new_leaves_allocated": new,
	                      "carry_forward": 1 if leave_type == SICK else 0,
	                      "description": f"Manual change by {frappe.session.user}: {reason}"})
	doc.insert(ignore_permissions=True)
	doc.submit()
	return doc.name


@frappe.whitelist()
def set_entitlement(employee: str, kind: str, days, reason: str = ""):
	"""kind: a Leave Type name (the balance becomes `days`) or "Statutory holidays taken"."""
	_need_manager()
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Please say why the figure is changed."))
	today = getdate(nowdate())
	if kind == "Statutory holidays taken":
		value = lo.valid_amount(days)
		frappe.db.set_value("Employee", employee, SH_FIELD, str(value), update_modified=False)
		result = employee
	elif frappe.db.exists("Leave Type", kind):
		result = _adjust(employee, kind, days, reason, today)
	else:
		frappe.throw(_("Unknown leave type"))
	frappe.get_doc("Employee", employee).add_comment(
		"Info", f"{kind} set to {days} by {frappe.session.user}: {reason}")
	return {"ok": True, "ref": result}
