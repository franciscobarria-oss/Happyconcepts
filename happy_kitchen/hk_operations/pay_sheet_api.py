"""Monthly pay sheet and payment slip (server side). Maths: pay_sheet.py. Pay and bank fields are
permlevel 1, so only HR Manager / System Manager can open the sheet or a slip. The slip is for
information; the provider's payslip stays the official one."""

import frappe
from frappe import _
from frappe.utils import add_days, formatdate, getdate

from happy_kitchen.hk_operations import pay_sheet as rules
from happy_kitchen.hk_operations.team import HOLIDAY_LIST, MANAGER_ROLES

FIELDS = ["name", "employee_name", "hk_contract_type", "hk_monthly_base", "hk_hourly_rate",
          "bank_name", "bank_ac_no", "date_of_joining", "relieving_date", "hk_prior_hourly_rate"]


def _check():
	if not set(frappe.get_roles()) & set(MANAGER_ROLES):
		frappe.throw(_("Only HR Manager or System Manager can open pay figures."), frappe.PermissionError)


def _employees(month, employee=None, relieving=None):
	first, last = rules.month_bounds(month)
	rows = frappe.get_all("Employee", filters={"name": employee} if employee else {}, fields=FIELDS,
	                      order_by="employee_name")
	if relieving:  # "what if they leave on this day" (leaver preview), nothing is saved
		for e in rows:
			e["relieving_date"] = relieving
	# someone with an earlier part-time rate may have hours before their (new) joining date
	return [e for e in rows if (e.get("hk_prior_hourly_rate") or not e.date_of_joining
	                            or getdate(e.date_of_joining) <= last)
	        and (not e.relieving_date or getdate(e.relieving_date) >= first)]


def _overtime(employee, first, last):
	if first > last:
		return 0, 0
	return frappe.db.sql(
		"select coalesce(sum(hours),0), coalesce(sum(amount),0) from `tabOvertime Entry` "
		"where docstatus=1 and employee=%s and date between %s and %s", (employee, first, last))[0]


def _month_rows(e, month) -> list[dict]:
	first, last = rules.month_bounds(month)
	# one extra day so an overnight shift that starts on the last day still finds its OUT
	checkins = [(c.log_type, c.time) for c in frappe.get_all(
		"Employee Checkin", filters={"employee": e.name, "time": ["between", [first, add_days(last, 1)]]},
		fields=["log_type", "time"], order_by="time")]
	joined = getdate(e.date_of_joining) if e.date_of_joining else None
	relieving = getdate(e.relieving_date) if e.relieving_date else None
	prior = rules.flt(e.get("hk_prior_hourly_rate"))
	kind = rules.contract_type(e.hk_contract_type, e.hk_monthly_base, e.hk_hourly_rate)
	out, own_first = [], first
	if prior and joined and joined > first:
		# the part-time line: hours and overtime before the monthly contract started
		pt_last = min(last, getdate(add_days(joined, -1)))
		hours = rules.worked_hours(checkins, first, pt_last)
		ot = _overtime(e.name, first, pt_last)
		if hours or ot[1]:
			row = rules.pay_row(rules.HOURLY, hourly_rate=prior, hours=hours, ot_hours=ot[0], ot_amount=ot[1])
			row["tag"] = "PT"
			row["no_clockout"] = rules.unclosed_shifts(checkins, first, pt_last)
			out.append(row)
		own_first = joined
	if not joined or joined <= last:
		ot = _overtime(e.name, own_first, last)
		days, month_days = rules.paid_days(first, last, joined, relieving)
		row = rules.pay_row(kind, e.hk_monthly_base, e.hk_hourly_rate,
		                    rules.worked_hours(checkins, own_first, last), ot[0], ot[1],
		                    days=days, month_days=month_days)
		row["tag"] = "FT" if prior else ""
		row["no_clockout"] = rules.unclosed_shifts(checkins, own_first, last)
		if kind == rules.MONTHLY and days < month_days:
			row["pro_rata"] = f"{days} of {month_days} days"
		out.append(row)
	if not out:
		return []
	if prior:
		# the 30-day free period counts from the first clock-in, not the later contract date
		first_in = frappe.db.sql("select min(time) from `tabEmployee Checkin` where employee=%s", e.name)[0][0]
		out = rules.month_mpf_on_last(out, getdate(first_in) if first_in else joined, last)
	else:
		out = rules.month_mpf_on_last(out, joined, last)
	return out


def sheet_rows(month, employee=None, relieving=None) -> list[dict]:
	out = []
	for e in _employees(month, employee, relieving):
		for row in _month_rows(e, month):
			name = f"{e.employee_name} ({row['tag']})" if row.get("tag") else e.employee_name
			row.update({"employee": e.name, "employee_name": name, "bank_name": e.bank_name,
			            "bank_ac_no": e.bank_ac_no})
			if row.get("pro_rata"):
				row["employee_name"] += f" - {row['pro_rata']}"
			row["problems"] = ", ".join(rules.problems(row))
			out.append(row)
	return out


@frappe.whitelist()
def rows(month):
	_check()
	return sheet_rows(month)


def _extras(employee, month):
	first, last = rules.month_bounds(month)
	leave = frappe.db.sql(
		"select leave_type, sum(total_leave_days) from `tabLeave Application` where docstatus=1 and "
		"status='Approved' and employee=%s and from_date <= %s and to_date >= %s group by leave_type",
		(employee, last, first))
	holidays = frappe.get_all("Holiday", filters={"parent": HOLIDAY_LIST, "holiday_date": ["between", [first, last]]},
	                          fields=["holiday_date", "description"], order_by="holiday_date")
	balances = frappe.db.sql(
		"select leave_type, sum(new_leaves_allocated) from `tabLeave Allocation` where docstatus=1 and employee=%s "
		"and from_date <= %s and to_date >= %s group by leave_type", (employee, last, first))
	return leave, holidays, balances


@frappe.whitelist()
def slip(employee, month):
	"""Bilingual PDF payment slip for one employee and month."""
	_check()
	row = sheet_rows(month, employee)
	if not row:
		frappe.throw(_("No such employee for that month."))
	leave, holidays, balances = _extras(employee, month)
	html = frappe.render_template("happy_kitchen/templates/pay_slip.html", {
		"r": rules.combine(row), "month": month, "leave": leave, "holidays": holidays, "balances": balances,
		"company": frappe.defaults.get_global_default("company") or "", "formatdate": formatdate})
	from frappe.utils.pdf import get_pdf
	frappe.local.response.filename = f"payment-slip-{employee}-{month}.pdf"
	frappe.local.response.filecontent = get_pdf(html)
	frappe.local.response.type = "pdf"
