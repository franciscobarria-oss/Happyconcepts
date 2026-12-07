# Copyright (c) 2026, Happy Kitchen and contributors
# For license information, please see license.txt

"""Samples sent, what they cost and how many led to an order, per customer or prospect."""

import frappe
from frappe import _

from happy_kitchen.hk_operations import sample_request_rules as rules


def execute(filters=None):
	f = frappe._dict(filters or {})
	cond, vals = ["docstatus < 2"], {}
	if f.from_date:
		cond.append("requested_on >= %(a)s"); vals["a"] = f.from_date
	if f.to_date:
		cond.append("requested_on <= %(b)s"); vals["b"] = f.to_date
	rows = frappe.db.sql(
		f"""select coalesce(nullif(customer_name, ''), prospect_name, '') as who, status, total_cost, first_order_value
		    from `tabSample Request` where {' and '.join(cond)}""", vals, as_dict=True)
	groups: dict[str, list] = {}
	for r in rows:
		groups.setdefault(r.who, []).append(r)
	data = []
	for who in sorted(groups):
		s = rules.conversion_summary(groups[who])
		data.append({"who": who, **s})
	if data:
		t = rules.conversion_summary(rows)
		data.append({"who": _("Total"), **t})
	cols = [
		{"fieldname": "who", "label": _("Customer / prospect"), "fieldtype": "Data", "width": 220},
		{"fieldname": "requests", "label": _("Requests"), "fieldtype": "Int", "width": 90},
		{"fieldname": "sent", "label": _("Sent"), "fieldtype": "Int", "width": 70},
		{"fieldname": "converted", "label": _("Converted"), "fieldtype": "Int", "width": 90},
		{"fieldname": "converted_pct", "label": _("Converted %"), "fieldtype": "Percent", "width": 100},
		{"fieldname": "cost", "label": _("Product cost"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "first_order_value", "label": _("First order value"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "cost_per_converted", "label": _("Cost per converted customer"), "fieldtype": "Currency", "width": 170},
	]
	return cols, data
