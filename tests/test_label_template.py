import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from happy_kitchen.hk_operations import label_template as lt  # noqa: E402

BASE = {"width_mm": 100, "height_mm": 150, "elements": [
	{"id": "a", "type": "text", "x": 5, "y": 5, "w": 90, "h": 20, "text": "{item_name}", "size_mm": 8, "bold": True},
	{"id": "b", "type": "text", "x": 5, "y": 30, "w": 90, "h": 8, "text": "Made: {made_on}   Best before: {best_before}"},
]}


def test_mm_to_px_at_300_dpi():
	assert lt.mm_to_px(25.4, 300) == 300
	assert lt.mm_to_px(100, 300) == 1181


def test_clean_rejects_tiny_or_unknown():
	with pytest.raises(ValueError):
		lt.clean({"width_mm": 5, "height_mm": 50})
	with pytest.raises(ValueError):
		lt.clean({"width_mm": 50, "height_mm": 50, "elements": [{"type": "script"}]})
	with pytest.raises(ValueError):
		lt.clean("x")


def test_clean_clamps_and_defaults():
	c = lt.clean({"width_mm": 50, "height_mm": 30, "elements": [{"type": "text", "x": -5, "y": 99, "w": 500, "text": "hi"}]})
	e = c["elements"][0]
	assert e["x"] == 0 and e["y"] == 30 and e["w"] == 50 and e["align"] == "left" and e["size_mm"] == 4


def test_clean_inputs_skip_item_fields_and_duplicates():
	c = lt.clean({"width_mm": 50, "height_mm": 30, "elements": [], "inputs": [
		{"key": "Made On!", "label": "Made", "kind": "date"}, {"key": "madeon"}, {"key": "item_name"}, {"key": ""}]})
	assert [i["key"] for i in c["inputs"]] == ["madeon"]


def test_placeholders_and_typed_keys():
	assert lt.placeholders(BASE) == ["item_name", "made_on", "best_before"]
	assert lt.typed_keys(BASE) == ["made_on", "best_before"]


def test_fill_blank_best_before_is_empty():
	assert lt.fill("Best before: {best_before}", {"made_on": "x"}) == "Best before: "
	assert lt.fill("{a}-{b}", {"a": "1", "b": None}) == "1-"


def test_render_size_and_ink():
	img = lt.render(lt.clean(BASE), {"item_name": "Chocolate Cookie 巧克力曲奇", "made_on": "07/12/2026"}, 300)
	assert img.size == (1181, 1772)
	assert img.mode == "1"
	assert img.getbbox() is not None and img.convert("L").getextrema()[0] == 0


def test_blank_label_is_white():
	img = lt.render(lt.clean({"width_mm": 50, "height_mm": 30, "elements": []}), {}, 203)
	assert img.convert("L").getextrema() == (255, 255)


def test_long_text_stays_in_its_box():
	layout = lt.clean({"width_mm": 50, "height_mm": 30, "elements": [
		{"type": "text", "x": 2, "y": 2, "w": 20, "h": 6, "text": "word " * 200, "size_mm": 5}]})
	img = lt.render(layout, {}, 300)
	x0, y0, x1, y1 = img.convert("L").point(lambda p: 255 - p).getbbox()
	assert x1 <= lt.mm_to_px(22.5, 300) and y1 <= lt.mm_to_px(8.6, 300)


def test_line_and_box_draw():
	layout = lt.clean({"width_mm": 50, "height_mm": 30, "elements": [
		{"type": "line", "x": 2, "y": 10, "w": 40, "h": 0.5}, {"type": "box", "x": 1, "y": 1, "w": 48, "h": 28}]})
	assert lt.render(layout, {}, 203).convert("L").getextrema()[0] == 0


def test_barcode_blank_value_draws_nothing_and_value_draws():
	e = {"type": "barcode", "x": 2, "y": 2, "w": 40, "h": 15, "value": "{code}", "kind": "CODE-39"}
	layout = lt.clean({"width_mm": 50, "height_mm": 30, "elements": [e]})
	assert lt.render(layout, {}, 300).convert("L").getextrema() == (255, 255)
	assert lt.render(layout, {"code": "ABC123"}, 300).convert("L").getextrema()[0] == 0


def test_fit_to_media():
	land = lt.render(lt.clean({"width_mm": 150, "height_mm": 100, "elements": []}), {}, 203)
	assert lt.fit_to_media(land, 100, 150).size == (land.height, land.width)
	assert lt.fit_to_media(land, 150, 100).size == land.size
	port = lt.render(lt.clean({"width_mm": 100, "height_mm": 150, "elements": []}), {}, 203)
	assert lt.fit_to_media(port, 100, 150).size == port.size


def test_starter_templates_are_valid_and_draw():
	from happy_kitchen.hk_operations.label_template_defaults import TEMPLATES

	assert set(TEMPLATES) == {"Simple text", "Simple text small", "Finished product", "Finished product 75x40", "Simple text 75x40"}
	for name, t in TEMPLATES.items():
		layout = lt.clean(t["layout"])
		assert len(layout["elements"]) == len(t["layout"]["elements"]), name
		img = lt.render(layout, {"text": "Hello", "item_name": "Cookie", "made_on": "07/12/2026"}, 300)
		assert img.getbbox() is not None, name


def test_finished_product_has_production_date_and_blank_best_before():
	from happy_kitchen.hk_operations.label_template_defaults import TEMPLATES

	layout = lt.clean(TEMPLATES["Finished product"]["layout"])
	texts = [lt.fill(e["text"], {"made_on": "07/12/2026"}) for e in layout["elements"] if e["type"] == "text"]
	assert "Production date: 07/12/2026" in texts
	assert "Best before: " in texts
	assert [i["key"] for i in layout["inputs"]] == ["made_on", "best_before"]
