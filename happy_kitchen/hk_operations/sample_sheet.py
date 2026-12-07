"""Samples board and A4 sheet: one page, laid out like the Samples tab of the old workbook.
/api/method/happy_kitchen.hk_operations.sample_sheet.sheet?dates=2026-12-02,2026-12-03  (or from= & to=, or week_of=)
Pure picking and grouping rules are in sample_request_rules.py."""

import frappe
from frappe.utils import add_days, format_datetime, formatdate, getdate, now_datetime, nowdate
from werkzeug.wrappers import Response

from happy_kitchen.hk_operations import sample_request_rules as rules

FIELDS = ["name", "status", "requested_on", "customer_name", "prospect_name", "contact", "brief", "internal_only", "make_on",
          "sample_date", "launch_date", "pricing_note", "price_quoted", "feedback", "follow_up_on", "total_cost"]


def build(days: list, include_waiting: bool = False) -> dict:
	reqs = frappe.get_all("Sample Request", fields=FIELDS, filters={"docstatus": ("<", 2)}, order_by="requested_on asc, name asc", limit_page_length=500)
	names = [r.name for r in reqs]
	items = frappe.get_all("Sample Request Item", filters={"parent": ("in", names or [""])}, order_by="parent, idx",
	                       fields=["parent", "item", "product_name", "flavour", "qty", "weight_g", "size_note", "recipe_of", "packaging_type",
	                               "pieces_per_pack", "pack_count", "label_needed", "tray_size", "packaging_note"])
	by = {}
	for i in items:
		by.setdefault(i.parent, []).append(rules.product_line(dict(i)))
	picked = []
	for r in reqs:
		r = dict(r)
		if rules.relevant_on(r, days) or (include_waiting and r["status"] == "Requested"):
			r["who"] = r.get("customer_name") or r.get("prospect_name") or ""
			r["lines"] = by.get(r["name"], [])
			r["steps"] = {str(x): rules.day_steps(r, x) for x in days}
			picked.append(r)
	return {"blocks": rules.group_blocks(picked), "count": len(picked)}


@frappe.whitelist()
def sheet(dates=None, frm=None, to=None, week_of=None, include_waiting=None, **kw):
	frappe.has_permission("Sample Request", "read", throw=True)
	frm = frm or kw.get("from")
	days = rules.parse_days(frm, to, dates, week_of) or rules.parse_days(week_of=nowdate())
	data = build(days, bool(int(include_waiting or 0)))
	monday = str(rules.parse_days(week_of=days[0])[0])
	context = {
		"d": data, "days": days, "day_keys": [str(x) for x in days], "dates_value": ",".join(str(x) for x in days),
		"b": frappe.get_attr("happy_kitchen.recipe_management.utils.get_recipe_branding")(),
		"printed": format_datetime(now_datetime(), "dd-MM-yyyy HH:mm"),
		"fmt": lambda x: x.strftime("%a %d %b") if x else "",
		"fdate": lambda x: formatdate(x, "dd-MM-yyyy") if x else "",
		"this_week": str(rules.parse_days(week_of=nowdate())[0]), "next_week": str(add_days(rules.parse_days(week_of=nowdate())[0], 7)),
		"week_start": monday, "waiting": bool(int(include_waiting or 0)),
		"range_label": formatdate(days[0]) + ("" if len(days) == 1 else " – " + formatdate(days[-1])),
	}
	html = frappe.render_template("happy_kitchen/templates/sample_sheet.html", context)
	return Response(html, content_type="text/html; charset=utf-8")
