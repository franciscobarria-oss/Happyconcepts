"""Staff Leave page: today's balances per person and manual corrections (HR / System Manager).
Rules: staff_leave.py. Corrections use HRMS's own update of a submitted allocation, which adds a
ledger entry for the difference, and are noted with a comment on the Employee."""

import frappe
from frappe import _
from frappe.utils import flt, get_first_day, get_last_day, getdate, nowdate

from happy_kitchen.hk_operations import hr_rules as rules
from happy_kitchen.hk_operations import staff_leave as pure
from happy_kitchen.hk_operations.hr_api import carried_annual_leave
from happy_kitchen.hk_operations.team import ANNUAL_LEAVE, MANAGER_ROLES

SICK = "Sick Leave"
MAIN_TYPES = (ANNUAL_LEAVE, SICK)
OTHER_TYPES = ("Substitute Holiday", "Maternity Leave", "Paternity Leave", "Compensatory Off")
FIELDS = ["name", "employee_name", "hk_short_name", "status", "employment_type", "hk_continuous_status",
          "hk_contract_type", "date_of_joining", "relieving_date", "holiday_list", "company",
          "hk_original_start_date", "hk_sh_adjust", "hk_sh_adjust_year", "department"]


def _as_of(e, today):
	if e.status != "Active" and e.relieving_date:
		return min(today, getdate(e.relieving_date))
	return today


def _balances(employee, on) -> dict:
	from hrms.hr.doctype.leave_application.leave_application import get_leave_details

	return get_leave_details(employee, on)["leave_allocation"]


def _holidays(name, cache) -> list:
	if name not in cache:
		cache[name] = [getdate(d) for d in frappe.get_all(
			"Holiday", filters={"parent": name, "weekly_off": 0}, pluck="holiday_date")] if name else []
	return cache[name]


def _sh(e, on, cache):
	"""None when statutory holidays can't be worked out (not entitled, or no start date / list)."""
	if not e.date_of_joining or e.status != "Active":
		return None  # holidays after someone has left are not theirs
	if e.employment_type != rules.FULL_TIME and not rules.is_continuous(e.hk_contract_type, e.hk_continuous_status):
		return None
	holidays = _holidays(e.holiday_list or frappe.db.get_value("Company", e.company, "default_holiday_list"), cache)
	year = rules.leave_year(on)[0].year
	adjustment = flt(e.hk_sh_adjust) if int(e.hk_sh_adjust_year or 0) == year else 0
	return pure.sh_left(holidays, getdate(e.date_of_joining), on, adjustment)


def _al_can_book(e, on, balance):
	"""A full-timer's annual leave that can be taken today: earned to date less what is booked."""
	if e.employment_type != rules.FULL_TIME or not e.date_of_joining or not balance:
		return None
	booked = sum(a.total_leave_days for a in frappe.get_all("Leave Application", filters={
		"employee": e.name, "leave_type": ANNUAL_LEAVE, "docstatus": ["<", 2],
		"status": ["not in", ["Rejected", "Cancelled"]],
		"from_date": ["between", list(rules.leave_year(on))]}, fields=["total_leave_days"]))
	original = getdate(e.hk_original_start_date) if e.hk_original_start_date else None
	earned = rules.accrued_annual_leave(getdate(e.date_of_joining), on, original)
	earned += carried_annual_leave(e.name, on)
	return max(0, min(flt(balance["remaining_leaves"]), earned - booked))


@frappe.whitelist()
def get_data() -> dict:
	frappe.only_for(MANAGER_ROLES)
	today = getdate(nowdate())
	cache, rows, used = {}, [], set()
	for e in frappe.get_all("Employee", fields=FIELDS, order_by="employee_name"):
		on = _as_of(e, today)
		found = _balances(e.name, on)
		used.update(found)
		leave = {lt: {"balance": flt(v["remaining_leaves"]), "taken": flt(v["leaves_taken"]),
		              "pending": flt(v["leaves_pending_approval"])} for lt, v in found.items()}
		rows.append({"employee": e.name, "name": e.hk_short_name or e.employee_name, "full_name": e.employee_name,
		             "status": e.status, "employment_type": e.employment_type, "department": e.department, "as_of": str(on),
		             "continuous": e.hk_continuous_status or "",
		             "group": pure.group_of(e.status, e.employment_type, e.hk_continuous_status),
		             "leave": leave, "sh": _sh(e, on, cache),
		             "al_can_book": _al_can_book(e, on, found.get(ANNUAL_LEAVE))})
	allocatable = set(frappe.get_all("Leave Type", filters={"is_lwp": 0}, pluck="name"))
	types = [t for t in (*MAIN_TYPES, *OTHER_TYPES) if t in allocatable]
	types += sorted(used - set(types))
	return {"today": str(today), "types": types, "rows": rows}


def _note(employee, text):
	frappe.get_doc("Employee", employee).add_comment("Info", text)


@frappe.whitelist(methods=["POST"])
def set_balance(employee: str, leave_type: str, balance: float, reason: str) -> None:
	"""Make today's balance equal `balance`."""
	frappe.only_for(MANAGER_ROLES)
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Please give a reason for the change."))
	wanted = flt(balance)
	if wanted < 0:
		frappe.throw(_("The balance cannot be below zero."))
	e = frappe.db.get_value("Employee", employee, FIELDS, as_dict=True)
	if not e:
		frappe.throw(_("Employee not found."))
	on = _as_of(e, getdate(nowdate()))
	current = flt((_balances(employee, on).get(leave_type) or {}).get("remaining_leaves"))
	name = frappe.db.get_value("Leave Allocation", {"employee": employee, "leave_type": leave_type, "docstatus": 1,
	                                                "from_date": ["<=", on], "to_date": [">=", on]})
	if name:
		doc = frappe.get_doc("Leave Allocation", name)
		try:
			doc.new_leaves_allocated = pure.new_allocation(flt(doc.new_leaves_allocated), current, wanted)
		except ValueError:
			frappe.throw(_("This balance is lower than the days carried forward allow. Edit the leave allocation itself."))
		doc.flags.ignore_permissions = True
		doc.save()
	else:
		start, end = (get_first_day(on), get_last_day(on)) if leave_type == SICK else rules.leave_year(on)
		if e.date_of_joining:
			start = max(getdate(start), getdate(e.date_of_joining))
		doc = frappe.get_doc({"doctype": "Leave Allocation", "employee": employee, "leave_type": leave_type,
		                      "from_date": start, "to_date": end, "new_leaves_allocated": wanted,
		                      "description": reason})
		doc.insert(ignore_permissions=True)
		doc.submit()
	_note(employee, "{0}: {1} → {2} ({3}). {4}".format(
		leave_type, f"{current:g}", f"{wanted:g}", doc.name, frappe.utils.escape_html(reason)))


@frappe.whitelist(methods=["POST"])
def set_sh(employee: str, balance: float, reason: str) -> None:
	"""Correct the statutory holidays left this leave year."""
	frappe.only_for(MANAGER_ROLES)
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Please give a reason for the change."))
	wanted = flt(balance)
	if wanted < 0:
		frappe.throw(_("The balance cannot be below zero."))
	e = frappe.db.get_value("Employee", employee, FIELDS, as_dict=True)
	if not e:
		frappe.throw(_("Employee not found."))
	on = _as_of(e, getdate(nowdate()))
	current = _sh(e, on, {})
	if current is None:
		frappe.throw(_("Statutory holidays do not apply to this person yet."))
	year = rules.leave_year(on)[0].year
	old = flt(e.hk_sh_adjust) if int(e.hk_sh_adjust_year or 0) == year else 0
	e.hk_sh_adjust, e.hk_sh_adjust_year = 0, year
	base = _sh(e, on, {})
	frappe.db.set_value("Employee", employee, {"hk_sh_adjust": wanted - base, "hk_sh_adjust_year": year})
	_note(employee, "Statutory holidays: {0} → {1} (adjustment {2} → {3}). {4}".format(
		f"{current:g}", f"{wanted:g}", f"{old:g}", f"{wanted - base:g}", frappe.utils.escape_html(reason)))
