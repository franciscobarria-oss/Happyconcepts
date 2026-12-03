import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, nowdate

from happy_kitchen.hk_operations import sample_request_rules as rules


class SampleRequest(Document):
	def validate(self):
		if not (self.customer or self.prospect_name):
			frappe.throw(_("Say who the samples are for: pick a customer or type a name."))
		if not self.items:
			frappe.throw(_("Add at least one product."))
		if not self.sent_by:
			self.sent_by = frappe.session.user
		for row in self.items:
			if not (row.item or row.product_name):
				frappe.throw(_("Row {0}: pick an item or type the product name.").format(row.idx))
			if flt(row.qty) <= 0:
				frappe.throw(_("Row {0}: quantity must be more than zero.").format(row.idx))
			info = (frappe.db.get_value("Item", row.item, ["item_name", "stock_uom", "valuation_rate"], as_dict=True) or {}) if row.item else {}
			if not row.product_name and info.get("item_name"):
				row.product_name = info["item_name"]
			if not row.uom:
				row.uom = info.get("stock_uom")
			# product cost only (valuation rate = recipe cost per unit); packaging is not counted
			row.unit_cost = flt(info.get("valuation_rate"))
			row.amount = rules.line_cost(row.qty, row.unit_cost)
		self.total_cost = rules.total_cost([{"qty": r.qty, "unit_cost": r.unit_cost} for r in self.items])
		if self.status in ("Sent", "Feedback received", "Converted", "Resend") and not self.sent_on:
			self.sent_on = self.sample_date or nowdate()
		if self.status == "Sent" and not self.follow_up_on:
			days = frappe.db.get_single_value("Recipe Settings", "sample_follow_up_days") or 7
			self.follow_up_on = rules.default_follow_up(self.sent_on, days)
