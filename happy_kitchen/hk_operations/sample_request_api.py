"""Sample Request: server side (Frappe). Pure rules are in sample_request_rules.py."""

import frappe
from frappe.utils import flt, nowdate

from happy_kitchen.hk_operations import sample_request_rules as rules

OPEN_FOR_CONVERSION = ("Sent", "Feedback received", "Resend")
MAKE_STATUSES = ("Confirmed", "Made internally", "Sent", "Feedback received", "Converted", "Resend")


def window_days() -> int:
	return int(frappe.db.get_single_value("Recipe Settings", "sample_conversion_days") or 30)


def rows_for_day(day: str) -> list[dict]:
	"""Product rows of requests going out (or made) on this day, in the shape of Sample Sent rows (item set only)."""
	out = frappe.db.sql(
		"""select r.name, i.item, i.product_name as item_name, i.qty, i.uom, r.customer_name, r.prospect_name as recipient,
		          i.parent as request
		   from `tabSample Request Item` i join `tabSample Request` r on r.name = i.parent
		   where r.sample_date = %(d)s and r.status in %(st)s and ifnull(i.item, '') != '' and r.docstatus < 2""",
		{"d": day, "st": MAKE_STATUSES}, as_dict=True)
	for o in out:
		stock_uom = frappe.db.get_value("Item", o.item, "stock_uom")
		factor = 1.0
		if o.uom and stock_uom and o.uom != stock_uom:
			factor = flt(frappe.db.get_value("UOM Conversion Detail", {"parent": o.item, "uom": o.uom}, "conversion_factor")) or 1.0
		o["stock_qty"] = flt(o.qty) * factor
	return out


def check_customer(customer: str) -> int:
	"""Move this customer's sent samples to Converted when a real order followed. Returns how many moved."""
	if not customer:
		return 0
	reqs = frappe.get_all("Sample Request", filters={"customer": customer, "status": ("in", OPEN_FOR_CONVERSION)},
	                      fields=["name", "status", "sample_date", "sent_on"])
	if not reqs:
		return 0
	orders = frappe.get_all("Sales Order", filters={"customer": customer, "docstatus": 1},
	                        fields=["name", "transaction_date as date", "grand_total as total", "hk_is_sample as is_sample"])
	moved = 0
	for r in reqs:
		hit = rules.is_converted(r.sent_on or r.sample_date, orders, window_days())
		if not hit:
			continue
		frappe.db.set_value("Sample Request", r.name, {
			"status": rules.status_for(r.status, True), "converted_sales_order": hit["name"],
			"first_order_value": hit["total"]}, update_modified=True)
		frappe.get_doc("Sample Request", r.name).add_comment("Info", f"Converted: first order {hit['name']} on {hit['date']}.")
		moved += 1
	return moved


def on_sales_order_submit(doc, method=None):
	if doc.get("hk_is_sample"):
		return
	try:
		check_customer(doc.customer)
	except Exception:
		frappe.log_error(title="Sample conversion check")


def scheduled_refresh():
	for c in {r.customer for r in frappe.get_all("Sample Request", filters={"status": ("in", OPEN_FOR_CONVERSION), "customer": ("is", "set")},
	                                                    fields=["customer"])}:
		check_customer(c)
	frappe.db.commit()


def waiting_lines() -> list[dict]:
	"""Today > Waiting on you: sample requests waiting for info, follow-ups due, samples to send today."""
	from frappe import _

	if not frappe.has_permission("Sample Request", "read"):
		return []
	today = nowdate()
	out = []
	n = frappe.db.count("Sample Request", {"status": "Requested"})
	if n:
		out.append({"label": _("Sample requests waiting for info"), "detail": _("{0} requests").format(n),
		            "route": "List/Sample Request?status=Requested", "tone": "warning"})
	due = frappe.db.count("Sample Request", {"status": ("in", ("Sent", "Resend")), "follow_up_on": ("<=", today)})
	if due:
		out.append({"label": _("Sample follow-ups due"), "detail": _("{0} requests").format(due),
		            "route": "List/Sample Request?status=Sent", "tone": "info"})
	go = frappe.db.count("Sample Request", {"status": ("in", ("Confirmed", "Made internally")), "sample_date": today, "internal_only": 0})
	if go:
		out.append({"label": _("Samples to send today"), "detail": _("{0} requests").format(go),
		            "route": f"List/Sample Request?sample_date={today}", "tone": "info"})
	return out


@frappe.whitelist()
def invoice_info(name: str) -> dict:
	"""Names and addresses for the HK Sample Invoice print format. Nothing is posted."""
	from frappe.contacts.doctype.address.address import get_address_display, get_default_address
	from frappe.utils import add_days, formatdate, getdate

	doc = frappe.get_doc("Sample Request", name)
	doc.check_permission("read")

	def addr(dt, dn, key=None):
		a = get_default_address(dt, dn, sort_key=key) if dn else None
		return (get_address_display(a) or "") if a else ""

	company = frappe.defaults.get_global_default("company") or frappe.db.get_single_value("Global Defaults", "default_company")
	cdoc = frappe.db.get_value("Company", company, ["company_name", "email"], as_dict=True) or {}
	issue = getdate(doc.sent_on or doc.sample_date or doc.requested_on or nowdate())
	who = doc.customer_name or doc.prospect_name or ""
	return {
		"company": cdoc.get("company_name") or company or "", "company_email": cdoc.get("email") or "",
		"company_address": addr("Company", company),
		"bill_to": who, "bill_address": addr("Customer", doc.customer, "is_primary_address"),
		"ship_address": addr("Customer", doc.customer, "is_shipping_address") or addr("Customer", doc.customer, "is_primary_address"),
		"issue": formatdate(issue, "d MMM yyyy"), "due": formatdate(add_days(issue, 30), "d MMM yyyy"),
		"lines": [{"description": f"Samples- {r.product_name or r.item}", "qty": flt(r.qty)} for r in doc.items],
	}
