"""Custom labels (editor templates + tablet printing).

Managers draw a template in the Label Editor (/app/label-editor); the kitchen picks one on
/app/kitchen-labels, fills the few typed fields, sees the exact picture and presses Print.
Print only queues a Label Job (kind Custom); the label agent draws and sends it, as for the
other labels. Never automatic: labels are always a button (project rule).
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from happy_kitchen.hk_operations import label_render as lr
from happy_kitchen.hk_operations import label_template as lt

SETTINGS = "Label Settings"
EDIT_ROLES = ("System Manager", "Stock Manager")
MAX_COPIES = 200
DEFAULT_DPI = 300  # the ZT411 is 300 dpi; the printer record's own dpi wins when a printer is chosen


def _layout(template: str) -> tuple[dict, dict]:
	frappe.has_permission("Label Template", "read", throw=True)
	doc = frappe.get_doc("Label Template", template)
	return doc, lt.clean(json.loads(doc.layout_json or "{}"))


def printer_for(template_doc=None, printer: str | None = None) -> str | None:
	"""The template's printer, else the default printer in Label Settings."""
	for p in (printer, template_doc.printer if template_doc else None, frappe.db.get_single_value(SETTINGS, "default_printer")):
		if p and frappe.db.exists("Label Printer", p):
			return p
	return None


def _media(printer: str | None) -> tuple[float, float, int]:
	if printer:
		p = frappe.db.get_value("Label Printer", printer, ["width_mm", "height_mm", "dpi"], as_dict=True)
		return flt(p.width_mm) or 100, flt(p.height_mm) or 150, cint(p.dpi) or DEFAULT_DPI
	return 100, 150, DEFAULT_DPI


# ------------------------------------------------------------------ tablet --

@frappe.whitelist()
def list_templates() -> list[dict]:
	frappe.has_permission("Label Template", "read", throw=True)
	rows = frappe.get_all("Label Template", filters={"enabled": 1}, fields=["name", "uses_item", "width_mm", "height_mm"], order_by="template_name")
	for r in rows:
		layout = lt.clean(json.loads(frappe.db.get_value("Label Template", r.name, "layout_json") or "{}"))
		r["inputs"] = _inputs(layout)
	return rows


def _inputs(layout: dict) -> list[dict]:
	"""What the tablet asks for: the declared inputs, plus any typed {placeholder} not declared."""
	declared = {i["key"]: i for i in layout["inputs"]}
	out = list(layout["inputs"])
	for k in lt.typed_keys(layout):
		if k not in declared:
			out.append({"key": k, "label": k.replace("_", " ").capitalize(), "kind": "date" if k.endswith(("_on", "_date")) or k in ("best_before", "use_by") else "text", "default": ""})
	return out


@frappe.whitelist()
def item_values(item: str) -> dict:
	"""What the ERP fills in from an item (see label_template.ITEM_FIELDS)."""
	frappe.has_permission("Item", "read", throw=True)
	from happy_kitchen.hk_operations import labels

	c = labels.label_content(item)
	net = flt(c.get("net_weight_g"))
	return {
		"item_code": item,
		"item_name": c.get("title") or item,
		"item_name_zh": frappe.db.get_value("Item", item, "hk_item_name_zh") or "",
		"ingredients": ("Ingredients: " + c["ingredients"]) if c.get("ingredients") else "",
		"allergens": c.get("contains") or "",
		"net_weight": f"Net Weight: {net:g}g" if net else "",
		"storage": ("Storage: " + c["storage"]) if c.get("storage") else "",
		"note": c.get("note") or "",
	}


def _values(layout: dict, values, item: str | None) -> dict:
	values = json.loads(values) if isinstance(values, str) else (values or {})
	out = {k: str(v)[:2000] for k, v in values.items() if isinstance(k, str)}
	if item:
		out = {**item_values(item), **{k: v for k, v in out.items() if v}}  # typed values win over the item's
	return out


@frappe.whitelist()
def preview(template: str, values=None, item: str | None = None, printer: str | None = None) -> dict:
	doc, layout = _layout(template)
	vals = _values(layout, values, item)
	w, h, dpi = _media(printer_for(doc, printer))
	img = lt.render(layout, vals, dpi)
	return {"png": lr.to_png_b64(img), "width_mm": layout["width_mm"], "height_mm": layout["height_mm"]}


@frappe.whitelist(methods=["POST"])
def print_label(template: str, values=None, item: str | None = None, copies: int | str = 1, printer: str | None = None) -> dict:
	doc, layout = _layout(template)
	if not cint(doc.enabled):
		frappe.throw(_("This template is switched off."))
	copies = cint(copies)
	if not 1 <= copies <= MAX_COPIES:
		frappe.throw(_("Copies must be between 1 and {0}.").format(MAX_COPIES))
	pr = printer_for(doc, printer)
	if not pr:
		frappe.throw(_("No label printer is set. A manager sets the default in Label Settings."))
	vals = _values(layout, values, item)
	job = frappe.get_doc({
		"doctype": "Label Job", "kind": "Custom", "status": "Queued", "printer": pr,
		"item": item or None, "item_name": vals.get("item_name") or doc.name,
		"qty": copies, "label_count": copies,
		"label_json": json.dumps({"template": doc.name, "layout": layout, "values": vals}, ensure_ascii=False),
	})
	job.insert(ignore_permissions=True)  # the tablet has no Label Job rights; the template read check above is the gate
	return {"job": job.name, "printer": pr}


@frappe.whitelist()
def job_state(job: str) -> dict:
	frappe.has_permission("Label Template", "read", throw=True)
	return frappe.db.get_value("Label Job", job, ["name", "status", "error"], as_dict=True) or {}


# ------------------------------------------------------------------ editor --

def _editor_only():
	if not set(EDIT_ROLES) & set(frappe.get_roles()):
		frappe.throw(_("Only managers can change label templates."), frappe.PermissionError)


@frappe.whitelist()
def editor_templates() -> list[dict]:
	_editor_only()
	return frappe.get_all("Label Template", fields=["name", "enabled", "width_mm", "height_mm"], order_by="template_name")


@frappe.whitelist()
def load_template(template: str) -> dict:
	_editor_only()
	doc = frappe.get_doc("Label Template", template)
	return {"name": doc.name, "enabled": doc.enabled, "uses_item": doc.uses_item, "printer": doc.printer,
	        "layout": lt.clean(json.loads(doc.layout_json or "{}"))}


@frappe.whitelist(methods=["POST"])
def save_template(template: str, layout, enabled: int | str = 1, uses_item: int | str = 0, printer: str | None = None) -> str:
	_editor_only()
	template = (template or "").strip()
	if not template:
		frappe.throw(_("Give the template a name."))
	layout = json.loads(layout) if isinstance(layout, str) else layout
	try:
		layout = lt.clean(layout)
	except ValueError as e:
		frappe.throw(_(str(e)))
	doc = frappe.get_doc("Label Template", template) if frappe.db.exists("Label Template", template) else frappe.new_doc("Label Template")
	doc.update({"template_name": template, "enabled": cint(enabled), "uses_item": cint(uses_item), "printer": printer or None,
	            "layout_json": json.dumps(layout, ensure_ascii=False)})
	doc.save()
	return doc.name


@frappe.whitelist(methods=["POST"])
def delete_template(template: str):
	_editor_only()
	frappe.delete_doc("Label Template", template)


@frappe.whitelist()
def sample_values(item: str | None = None) -> dict:
	"""Values for the editor's live preview: a real item's when given, else made-up ones."""
	_editor_only()
	if item:
		return {**item_values(item), "made_on": nowdate()}
	return {
		"item_code": "SKU-0001", "item_name": "Chocolate Cookie", "item_name_zh": "巧克力曲奇",
		"ingredients": "Ingredients: Wheat flour, butter, sugar, chocolate chips, eggs.",
		"allergens": "This product contains wheat, milk, egg, soy and their products.",
		"net_weight": "Net Weight: 80g", "storage": "Storage: Store in a cool dry place", "note": "For immediate consumption after opening", "made_on": "07/12/2026", "best_before": "",
	}


@frappe.whitelist()
def render_layout(layout, values=None, printer: str | None = None) -> dict:
	"""Preview of an unsaved layout (the editor's Preview button): the same drawing the printer gets."""
	_editor_only()
	layout = lt.clean(json.loads(layout) if isinstance(layout, str) else layout)
	vals = json.loads(values) if isinstance(values, str) else (values or {})
	w, h, dpi = _media(printer_for(None, printer))
	return {"png": lr.to_png_b64(lt.render(layout, vals, dpi))}


def agent_label(job, p) -> dict:
	"""Printer data for a Custom job (called by labels.agent_poll)."""
	content = json.loads(job.label_json or "{}")
	layout = lt.clean(content.get("layout") or {})
	w, h, dpi = flt(p.width_mm) or 100, flt(p.height_mm) or 150, cint(p.dpi) or DEFAULT_DPI
	img = lt.fit_to_media(lt.render(layout, content.get("values") or {}, dpi), w, h)
	copies = max(1, cint(job.label_count) or 1)
	if p.mode == "PNG (CUPS)":
		return {"png": lr.to_png_b64(img), "copies": copies}
	return {"zpl": lr.to_zpl(img, copies), "copies": copies}
