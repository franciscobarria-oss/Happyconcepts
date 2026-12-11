"""Starter label templates for the tablet label printer (idempotent: only creates missing ones)."""

import json

import frappe

from happy_kitchen.hk_operations import label_template as lt
from happy_kitchen.hk_operations.label_template_defaults import TEMPLATES


def execute():
	frappe.reload_doc("hk_operations", "doctype", "label_template")
	frappe.reload_doc("hk_operations", "doctype", "label_job")
	for name, t in TEMPLATES.items():
		if frappe.db.exists("Label Template", name):
			continue
		layout = lt.clean(t["layout"])
		frappe.get_doc({
			"doctype": "Label Template", "template_name": name, "enabled": 1, "uses_item": t["uses_item"],
			"layout_json": json.dumps(layout, ensure_ascii=False),
		}).insert(ignore_permissions=True)
