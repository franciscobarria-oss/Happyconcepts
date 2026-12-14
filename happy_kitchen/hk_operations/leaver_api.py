"""Mark an employee as Left: preview what is owed, then set Status and Relieving Date (Employee form,
public/js/employee.js). HR Manager / System Manager only. Rules: leaver.py. Nothing is posted to payroll."""

import frappe
from frappe import _
from frappe.utils import flt, formatdate, getdate

from happy_kitchen.hk_operations import hr_rules as rules
from happy_kitchen.hk_operations import leaver as pure
from happy_kitchen.hk_operations.hr_api import carried_annual_leave
from happy_kitchen.hk_operations.pay_sheet_api import sheet_rows
from happy_kitchen.hk_operations.team import ANNUAL_LEAVE, MANAGER_ROLES

FIELDS = ["name", "employee_name", "status", "employment_type", "date_of_joining", "hk_original_start_date",
          "hk_monthly_base", "hk_hourly_rate", "hk_hours_per_day", "hk_sh_adjust", "hk_sh_adjust_year"]


def _load(employee, last_day):
	e = frappe.db.get_value("Employee", employee, FIELDS, as_dict=True)
	if not e:
		frappe.throw(_("Employee not found."))
	if not e.date_of_joining:
		frappe.throw(_("The employee needs a Date of Joining first."))
	last = getdate(last_day)
	if last < getdate(e.date_of_joining):
		frappe.throw(_("The last day cannot be before the Date of Joining."))
	return e, last


@frappe.whitelist()
def preview(employee: str, last_day: str) -> dict:
	frappe.only_for(MANAGER_ROLES)
	e, last = _load(employee, last_day)
	joined = getdate(e.date_of_joining)
	original = getdate(e.hk_original_start_date) if e.hk_original_start_date else None
	first, _end = rules.leave_year(last)
	if e.employment_type == rules.FULL_TIME:
		earned = rules.accrued_annual_leave(joined, last, original)
		carried = carried_annual_leave(employee, last)
		note = ""
	else:
		earned = carried = 0
		note = _("Not a full-time employee: annual leave is not worked out here, please check it by hand.")
	taken = frappe.db.sql(
		"""select coalesce(sum(total_leave_days), 0) from `tabLeave Application`
		where employee=%s and leave_type=%s and docstatus=1 and status='Approved'
		and from_date between %s and %s""", (employee, ANNUAL_LEAVE, first, last))[0][0]
	sh = flt(e.hk_sh_adjust) if int(e.hk_sh_adjust_year or 0) == first.year else 0
	wage = pure.daily_wage(e.hk_monthly_base, e.hk_hourly_rate, e.hk_hours_per_day)
	month = last.strftime("%Y-%m")
	rows = sheet_rows(month, employee, relieving=last)
	net = sum(r["net"] for r in rows)
	out = pure.settle(earned, carried, taken, sh, wage, net, [
		{"name": r["employee_name"], "total": r["total"], "mpf_employee": r["mpf_employee"], "net": r["net"]}
		for r in rows])
	later = frappe.db.count("Leave Allocation", {"employee": employee, "docstatus": 1, "from_date": [">", last]})
	booked = frappe.db.count("Leave Application", {"employee": employee, "docstatus": ["<", 2],
	                         "status": ["in", ["Open", "Approved"]], "from_date": [">", last]})
	out.update({"employee": employee, "employee_name": e.employee_name, "last_day": str(last), "month": month,
	            "joined": str(joined), "note": note, "allocations_after": later, "leave_after": booked,
	            "already_left": e.status == "Left"})
	return out


@frappe.whitelist(methods=["POST"])
def mark_left(employee: str, last_day: str) -> dict:
	"""Set Status = Left and Relieving Date, and note the figures shown on the Employee."""
	frappe.only_for(MANAGER_ROLES)
	e, last = _load(employee, last_day)
	if e.status == "Left":
		frappe.throw(_("This employee is already marked as Left."))
	summary = preview(employee, last_day)
	doc = frappe.get_doc("Employee", employee)
	doc.status = "Left"
	doc.relieving_date = last
	doc.save()
	lines = "; ".join(f"{_(l['item'])} {l['days']:g} {_('days')}" for l in summary["lines"])
	doc.add_comment("Info", _("Marked as Left on {0} by {1}. Owed at that point: {2}. Final month net pay {3}.").format(
		formatdate(last), frappe.session.user, lines, summary["salary_net"]))
	return summary
