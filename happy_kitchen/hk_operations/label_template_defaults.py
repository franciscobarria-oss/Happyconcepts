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
				_t("o1", 5, 106, 90, 6, "{note}", 3),
				_line("l2", 5, 113, 90),
				_t("d1", 5, 116, 90, 9, "Production date: {made_on}", 4.5, True),
				_t("d2", 5, 127, 90, 9, "Best before: {best_before}", 4.5, True),
			],
		},
	},
	# The roll Francisco bought is 75 x 40 mm (2026-12-11): small type, same content.
	"Finished product 75x40": {
		"uses_item": 1,
		"layout": {
			"width_mm": 75, "height_mm": 40,
			"inputs": DATE_INPUTS,
			"elements": [
				_t("n1", 2, 1.5, 71, 6, "{item_name}", 4, True),
				_t("n2", 2, 7.5, 71, 4.5, "{item_name_zh}", 3),
				_t("i1", 2, 12.5, 71, 11, "{ingredients}", 1.9),
				_t("a1", 2, 23.5, 71, 4.5, "{allergens}", 1.9, True),
				_t("s1", 2, 28, 71, 3, "{net_weight}  {storage}", 2),
				_t("o1", 2, 31, 71, 3, "{note}", 1.8),
				_t("d1", 2, 35, 33, 4, "Made: {made_on}", 2.4, True),
				_t("d2", 36, 35, 37, 4, "Best before: {best_before}", 2.4, True),
			],
		},
	},
	"Simple text 75x40": {
		"uses_item": 0,
		"layout": {
			"width_mm": 75, "height_mm": 40,
			"inputs": [{"key": "text", "label": "Text", "kind": "multiline", "default": ""}],
			"elements": [_t("t1", 2, 2, 71, 36, "{text}", 6, True, "center")],
		},
	},
}
