"""End-to-end check of tablet labels (rolled back).
bench --site hcl-erp.fbs-host.com execute happy_kitchen.e2e.label_custom.run"""

import json

import frappe

from happy_kitchen.hk_operations import label_custom as lc
from happy_kitchen.hk_operations import labels


def run():
	frappe.set_user("Administrator")
	try:
		frappe.reload_doc("hk_operations", "doctype", "label_template")
		name = "E2E-label-template"
		layout = {"width_mm": 100, "height_mm": 150, "elements": [
			{"type": "text", "x": 5, "y": 5, "w": 90, "h": 12, "text": "Made {made_on} BB {best_before}", "size_mm": 5}]}
		assert lc.save_template(name, json.dumps(layout)) == name
		assert name in [t["name"] for t in lc.list_templates()]
		keys = [i["key"] for i in next(t for t in lc.list_templates() if t["name"] == name)["inputs"]]
		assert keys == ["made_on", "best_before"], keys

		assert lc.preview(name, json.dumps({"made_on": "07/12/2026"}))["png"]

		printer = frappe.db.get_value("Label Printer", {"enabled": 1}, "name")
		if not printer:
			printer = frappe.get_doc({"doctype": "Label Printer", "printer_name": "E2E-printer", "enabled": 1, "mode": "ZPL", "dpi": "300", "width_mm": 100, "height_mm": 150}).insert().name
		r = lc.print_label(name, json.dumps({"made_on": "07/12/2026"}), copies=3, printer=printer)
		job = frappe.get_doc("Label Job", r["job"])
		assert job.kind == "Custom" and job.status == "Queued" and job.label_count == 3

		out = lc.agent_label(job, frappe.get_doc("Label Printer", printer))
		assert out["zpl"].startswith("^XA") and out["copies"] == 3
		assert labels.job_preview(job.name)["png"]

		try:
			lc.print_label(name, copies=0, printer=printer)
			raise AssertionError("0 copies must be refused")
		except frappe.ValidationError:
			pass
		print("label_custom e2e OK")
	finally:
		frappe.db.rollback()
