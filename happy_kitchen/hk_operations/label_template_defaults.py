"""Starting label templates (plain data, tested in tests/test_label_template.py).

Francisco, 2026-12-07: two options to begin with: simple text, and a finished product with the
date of production and a blank Best before (written by hand for now). Sizes: 100 x 150 mm and 50 x 30 mm.
"""

DATE_INPUTS = [
	{"key": "made_on", "label": "Production date", "kind": "date", "default": "today"},
	{"key": "best_before", "label": "Best before (leave blank)", "kind": "date", "default": ""},
]


def _t(id_, x, y, w, h, text, size, bold=False, align="left"):
	return {"id": id_, "type": "text", "x": x, "y": y, "w": w, "h": h, "text": text, "size_mm": size, "bold": bold, "align": align}


def _line(id_, x, y, w):
	return {"id": id_, "type": "line", "x": x, "y": y, "w": w, "h": 0.4, "thickness_mm": 0.4}


TEMPLATES = {
	"Simple text": {
		"uses_item": 0,
		"layout": {
			"width_mm": 100, "height_mm": 150,
			"inputs": [{"key": "text", "label": "Text", "kind": "multiline", "default": ""}],
			"elements": [_t("t1", 6, 6, 88, 138, "{text}", 10, True, "center")],
		},
	},
	"Simple text small": {
		"uses_item": 0,
		"layout": {
			"width_mm": 50, "height_mm": 30,
			"inputs": [{"key": "text", "label": "Text", "kind": "multiline", "default": ""}],
			"elements": [_t("t1", 2, 2, 46, 26, "{text}", 5, True, "center")],
		},
	},
	"Finished product": {
		"uses_item": 1,
		"layout": {
			"width_mm": 100, "height_mm": 150,
			"inputs": DATE_INPUTS,
			"elements": [
				_t("n1", 5, 5, 90, 16, "{item_name}", 7, True),
				_t("n2", 5, 22, 90, 10, "{item_name_zh}", 5),
				_line("l1", 5, 34, 90),
				_t("i1", 5, 37, 90, 40, "{ingredients}", 3),
				_t("a1", 5, 78, 90, 14, "{allergens}", 3, True),
				_t("w1", 5, 93, 90, 6, "{net_weight}", 3.5),
				_t("s1", 5, 100, 90, 6, "{storage}", 3.5),
				_line("l2", 5, 108, 90),
				_t("d1", 5, 111, 90, 9, "Production date: {made_on}", 4.5, True),
				_t("d2", 5, 122, 90, 9, "Best before: {best_before}", 4.5, True),
			],
		},
	},
}
