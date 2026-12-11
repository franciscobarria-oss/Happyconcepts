"""Custom label templates: a layout (JSON) drawn by the editor and rendered to a picture.

A layout is plain data, in millimetres, so the same template prints on any dpi:

	{"width_mm": 100, "height_mm": 150,
	 "inputs": [{"key": "made_on", "label": "Production date", "kind": "date"}, ...],
	 "elements": [{"id": "e1", "type": "text", "x": 5, "y": 5, "w": 90, "h": 12,
	               "text": "{item_name}", "size_mm": 6, "bold": true, "align": "left"}, ...]}

Element types: text (with {placeholders} filled from the values), line, box, barcode
(provision only: drawn when a value is given). Text shrinks until it fits its box.
Pure drawing helpers live in label_render; this module is unit-tested in tests/test_label_template.py.
"""

from __future__ import annotations

import re

from PIL import Image, ImageDraw

from happy_kitchen.hk_operations import label_render as lr

ELEMENT_TYPES = ("text", "line", "box", "barcode")
INPUT_KINDS = ("text", "multiline", "date", "number")
ALIGNS = ("left", "center", "right")
MAX_ELEMENTS = 60
MAX_MM = 300.0
# Things the ERP can fill in from the item (see label_custom.item_values); anything else is typed.
ITEM_FIELDS = ("item_name", "item_name_zh", "item_code", "ingredients", "allergens", "net_weight", "storage", "note")
_PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")


def mm_to_px(mm: float, dpi: int) -> int:
	return int(round(float(mm) / 25.4 * dpi))


def _num(v, default=0.0, lo=0.0, hi=MAX_MM) -> float:
	try:
		n = float(v)
	except (TypeError, ValueError):
		return default
	return min(hi, max(lo, n))


def clean(layout: dict) -> dict:
	"""Check and tidy a layout from the editor; raises ValueError when it cannot be used."""
	if not isinstance(layout, dict):
		raise ValueError("The label layout is not valid.")
	w = _num(layout.get("width_mm"), 0, 0, MAX_MM)
	h = _num(layout.get("height_mm"), 0, 0, MAX_MM)
	if w < 10 or h < 10:
		raise ValueError("The label must be at least 10 mm wide and 10 mm high.")
	elements = layout.get("elements") or []
	if not isinstance(elements, list) or len(elements) > MAX_ELEMENTS:
		raise ValueError(f"A label can have at most {MAX_ELEMENTS} elements.")
	out = []
	for i, e in enumerate(elements):
		if not isinstance(e, dict) or e.get("type") not in ELEMENT_TYPES:
			raise ValueError("Unknown element type.")
		c = {
			"id": str(e.get("id") or f"e{i + 1}")[:20],
			"type": e["type"],
			"x": _num(e.get("x"), 0, 0, w),
			"y": _num(e.get("y"), 0, 0, h),
			"w": _num(e.get("w"), 10, 0.2, w),
			"h": _num(e.get("h"), 5, 0.2, h),
		}
		if e["type"] == "text":
			c.update(
				text=str(e.get("text") or "")[:2000],
				size_mm=_num(e.get("size_mm"), 4, 1.5, 60),
				bold=bool(e.get("bold")),
				align=e.get("align") if e.get("align") in ALIGNS else "left",
			)
		elif e["type"] == "barcode":
			c.update(value=str(e.get("value") or "")[:60], kind=str(e.get("kind") or "CODE-128")[:12])
		else:
			c["thickness_mm"] = _num(e.get("thickness_mm"), 0.4, 0.1, 5)
		out.append(c)
	inputs, seen = [], set()
	for f in layout.get("inputs") or []:
		key = re.sub(r"[^a-z0-9_]", "", str((f or {}).get("key") or "").lower())[:30]
		if not key or key in seen or key in ITEM_FIELDS:
			continue
		seen.add(key)
		inputs.append({
			"key": key,
			"label": str(f.get("label") or key)[:60],
			"kind": f.get("kind") if f.get("kind") in INPUT_KINDS else "text",
			"default": str(f.get("default") or "")[:200],
		})
	return {"width_mm": w, "height_mm": h, "inputs": inputs, "elements": out}


def placeholders(layout: dict) -> list[str]:
	"""Every {name} used in the text elements, in order, once."""
	seen: list[str] = []
	for e in layout.get("elements") or []:
		if e.get("type") == "text":
			for k in _PLACEHOLDER.findall(e.get("text") or ""):
				if k not in seen:
					seen.append(k)
	return seen


def typed_keys(layout: dict) -> list[str]:
	"""Placeholders the person has to type (not filled from the item)."""
	return [k for k in placeholders(layout) if k not in ITEM_FIELDS]


def fill(text: str, values: dict) -> str:
	"""Replace {name} by its value; a missing or blank value leaves nothing (a blank line, for a blank best-before)."""
	return _PLACEHOLDER.sub(lambda m: str(values.get(m.group(1)) or ""), text or "")


def _draw_text(d: ImageDraw.ImageDraw, e: dict, text: str, dpi: int) -> None:
	x, y, w, h = (mm_to_px(e[k], dpi) for k in ("x", "y", "w", "h"))
	kind = "bold" if e.get("bold") else "regular"
	size = mm_to_px(e["size_mm"], dpi)
	min_size = max(8, mm_to_px(1.5, dpi))
	while True:
		font = lr._font(kind, size, text)
		rows: list[str] = []
		for para in text.split("\n"):
			rows += lr._wrap(d, para, font, w) if para.strip() else [""]
		step = round(size * 1.18)
		if len(rows) * step <= h or size <= min_size:
			break
		size = max(min_size, int(size * 0.92))
	for i, row in enumerate(rows):
		if (i + 1) * step > h + step * 0.4 and size <= min_size:
			break  # cannot fit even at the smallest size: cut, never draw outside the box
		tw = d.textlength(row, font=font)
		dx = {"left": 0, "center": (w - tw) / 2, "right": w - tw}[e.get("align", "left")]
		d.text((x + max(0, dx), y + i * step), row, font=font, fill=0)


def _draw_barcode(img: Image.Image, e: dict, dpi: int) -> None:
	value = (e.get("value") or "").strip()
	if not value:
		return
	try:
		modules, caption = lr.barcode_modules(e.get("kind") or "CODE-128", value)
	except Exception:
		return  # a value the barcode type cannot encode: leave it out, the preview shows the gap
	x, y, w, h = (mm_to_px(e[k], dpi) for k in ("x", "y", "w", "h"))
	d = ImageDraw.Draw(img)
	text_h = max(10, round(h * 0.2))
	unit = max(1, w // len(modules))
	left = x + (w - unit * len(modules)) // 2
	for i, m in enumerate(modules):
		if m == "1":
			d.rectangle([left + i * unit, y, left + (i + 1) * unit - 1, y + h - text_h - 2], fill=0)
	f = lr._font("regular", text_h, caption)
	d.text((x + (w - d.textlength(caption, font=f)) / 2, y + h - text_h), caption, font=f, fill=0)


def render(layout: dict, values: dict, dpi: int = 300) -> Image.Image:
	"""The label as a 1-bit picture, at the layout's own orientation (what you see stuck on the pack)."""
	W, H = mm_to_px(layout["width_mm"], dpi), mm_to_px(layout["height_mm"], dpi)
	img = Image.new("1", (W, H), 1)
	d = ImageDraw.Draw(img)
	for e in layout.get("elements") or []:
		t = e.get("type")
		if t == "text":
			_draw_text(d, e, fill(e.get("text") or "", values), dpi)
		elif t == "line":
			th = max(1, mm_to_px(e.get("thickness_mm") or 0.4, dpi))
			x, y, w, h = (mm_to_px(e[k], dpi) for k in ("x", "y", "w", "h"))
			# a line is the longer side of its box
			if w >= h:
				d.rectangle([x, y, x + w, y + th - 1], fill=0)
			else:
				d.rectangle([x, y, x + th - 1, y + h], fill=0)
		elif t == "box":
			th = max(1, mm_to_px(e.get("thickness_mm") or 0.4, dpi))
			x, y, w, h = (mm_to_px(e[k], dpi) for k in ("x", "y", "w", "h"))
			d.rectangle([x, y, x + w, y + h], outline=0, width=th)
		elif t == "barcode":
			_draw_barcode(img, {**e, "value": fill(e.get("value") or "", values)}, dpi)
	return img


def fit_to_media(img: Image.Image, media_w_mm: float, media_h_mm: float) -> Image.Image:
	"""Turn the picture a quarter turn when the roll is fed the other way round (a 150 x 100 label on a 100 x 150 roll)."""
	if (img.width < img.height) != (media_w_mm < media_h_mm) and img.width != img.height:
		return img.transpose(Image.Transpose.ROTATE_90)
	return img
