"""Sample Request: cost (product only), daily plan feed and highlight, conversion, A4 sheet, invoice. Rolled back."""

import frappe
from frappe.utils import add_days, nowdate

from happy_kitchen.hk_operations import daily_overview_sheet as overview
from happy_kitchen.hk_operations import sample_request_api as api
from happy_kitchen.hk_operations import sample_sheet

P = "E2E-SMP-"


def _check(cond, msg):
	if not cond:
		raise AssertionError(msg)


def run():
	frappe.set_user("Administrator")
	company = frappe.defaults.get_global_default("company")
	abbr = frappe.db.get_value("Company", company, "abbr")
	day = add_days(nowdate(), 410)
	try:
		group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
		terr = frappe.db.get_value("Territory", {"is_group": 0}, "name")
		cust = frappe.get_doc({"doctype": "Customer", "customer_name": P + "HOTEL", "customer_type": "Company",
		                       "customer_group": group, "territory": terr}).insert().name
		item = frappe.get_doc({"doctype": "Item", "item_code": P + "COOKIE", "item_name": P + "COOKIE", "stock_uom": "Nos",
		                       "item_group": "Products", "is_stock_item": 1, "is_sales_item": 1, "valuation_rate": 2.5}).insert().name

		req = frappe.get_doc({
			"doctype": "Sample Request", "customer": cust, "status": "Confirmed", "internal_only": 0,
			"make_on": add_days(day, -1), "sample_date": day, "brief": "Use the Ritz recipe",
			"items": [
				{"item": item, "qty": 4, "weight_g": 30, "packaging_type": "Individual bag", "pieces_per_pack": 2, "pack_count": 2},
				{"product_name": "New stars (butter)", "qty": 6, "packaging_type": "Box", "tray_size": "60 x 40 cm"},
			],
		}).insert()
		_check(req.name.startswith("SMP-"), f"name {req.name}")
		_check(abs(req.total_cost - 10.0) < 1e-6, f"cost {req.total_cost}")  # 4 x 2.50 + new product 0
		_check(req.items[0].packaging_type == "Individual bag", "packaging kept")

		# daily plan: the item row counts, is listed in the box and is highlighted; the new product has no item so it only shows on the sheet
		data = overview.build(str(day))
		_check([(r["item"], r["qty"]) for r in data["samples"]] == [(item, 4)], f"box {data['samples']}")
		need = next(n for n in data["needs"] if n["code"] == item)
		_check(need["need"].startswith("4") and need["has_sample"], f"need {need}")
		resp = overview.sheet(str(day))
		_check(b"SAMPLE" in resp.data, "highlight tag on the overview")

		# A4 sheet: pick two days, one request shows with its steps
		page = sample_sheet.sheet(dates=f"{add_days(day, -1)},{day}")
		_check(req.name.encode() in page.data and b"1st round internal" in page.data and b"Send to customer" in page.data, "sheet")
		_check(b"Use the Ritz recipe" in page.data and b"2 pcs per pack" in page.data, "sheet brief and packaging")
		week = sample_sheet.sheet(week_of=str(day))
		_check(req.name.encode() in week.data, "week view")

		# invoice data
		info = api.invoice_info(req.name)
		_check(info["lines"][0]["description"] == f"Samples- {P}COOKIE" and info["due"], f"invoice {info}")

		# Sent -> follow-up date default; then a real order converts it
		req.reload()
		req.status = "Sent"
		req.save()
		_check(req.sent_on and req.follow_up_on, "sent date and follow-up set")
		sent_day = str(req.sent_on)
		so = frappe.get_doc({"doctype": "Sales Order", "customer": cust, "company": company, "transaction_date": nowdate(),
		                     "delivery_date": add_days(nowdate(), 1),
		                     "items": [{"item_code": item, "qty": 10, "rate": 12, "delivery_date": add_days(nowdate(), 1),
		                                "warehouse": f"Finished Goods - {abbr}"}]}).insert()
		so.submit()  # nowdate is long before the sample day: outside the window, no conversion
		req.reload()
		_check(req.status == "Sent" and not req.converted_sales_order, f"early order must not convert ({sent_day})")
		frappe.db.set_value("Sample Request", req.name, {"sent_on": nowdate(), "sample_date": nowdate()})
		_check(api.check_customer(cust) == 1, "order inside the window converts")
		req.reload()
		_check(req.status == "Converted" and req.converted_sales_order == so.name and req.first_order_value == 120, f"converted {req.status}")

		# Today lines
		frappe.db.set_value("Sample Request", req.name, "status", "Requested")
		_check(any("waiting for info" in l["label"] for l in api.waiting_lines()), "waiting line")
	finally:
		frappe.db.rollback()
	print("samples e2e: ok")
