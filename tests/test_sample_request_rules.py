from datetime import date

from happy_kitchen.hk_operations import sample_request_rules as r


def test_cost_rounds_to_four_places_and_ignores_blanks():
	assert r.line_cost(3, 0.12345) == 0.3704
	assert r.total_cost([{"qty": 2, "unit_cost": 1.5}, {"qty": None, "unit_cost": 9}, {}]) == 3.0


def test_follow_up_default_and_overdue():
	assert r.default_follow_up("2026-12-03", 7) == date(2026, 12, 10)
	assert r.default_follow_up(None) is None
	assert r.is_overdue("Sent", "2026-12-01", "2026-12-03")
	assert not r.is_overdue("Converted", "2026-12-01", "2026-12-03")
	assert not r.is_overdue("Sent", "2026-12-03", "2026-12-03")


def test_conversion_uses_first_real_order_within_30_days():
	orders = [
		{"name": "SO-3", "date": "2026-12-20", "total": 500, "is_sample": 0},
		{"name": "SO-1", "date": "2026-12-05", "total": 0, "is_sample": 0},      # zero total
		{"name": "SO-2", "date": "2026-12-06", "total": 90, "is_sample": 1},     # sample order
		{"name": "SO-0", "date": "2026-11-30", "total": 800, "is_sample": 0},    # before the sample
		{"name": "SO-9", "date": "2027-01-15", "total": 800, "is_sample": 0},    # after the window
	]
	assert r.is_converted("2026-12-03", orders, 30)["name"] == "SO-3"
	assert r.is_converted("2026-12-03", orders[1:3], 30) is None
	assert r.is_converted("2026-12-03", [{"name": "A", "date": "2026-12-03", "total": 1}], 30)["name"] == "A"
	assert r.is_converted(None, orders) is None


def test_status_moves_only_forward_automatically():
	assert r.status_for("Sent", True) == "Converted"
	assert r.status_for("Resend", True) == "Converted"
	assert r.status_for("Declined", True) == "Declined"
	assert r.status_for("Confirmed", True) == "Confirmed"
	assert r.status_for("Sent", False) == "Sent"


def test_blocks_match_the_old_sheet():
	assert r.block_of("Requested") == "Requested"
	assert r.block_of("Made internally") == "Confirmed"
	assert r.block_of("Feedback received") == "Sent"
	g = r.group_blocks([
		{"name": "B", "status": "Sent", "requested_on": "2026-11-20"},
		{"name": "A", "status": "Sent", "requested_on": "2026-11-17"},
		{"name": "C", "status": "Requested", "requested_on": "2026-11-21"},
	])
	assert [x["key"] for x in g] == ["Sent", "Requested"]
	assert [x["name"] for x in g[0]["rows"]] == ["A", "B"]


def test_day_steps_follow_the_weekday_grid():
	req = {"status": "Confirmed", "make_on": "2026-12-02", "sample_date": "2026-12-03"}
	assert r.day_steps(req, "2026-12-02") == [r.STEP_INTERNAL]
	assert r.day_steps(req, "2026-12-03") == [r.STEP_SEND]
	assert r.day_steps(req, "2026-12-04") == []
	assert r.day_steps({**req, "internal_only": 1}, "2026-12-03") == [r.STEP_INTERNAL_ONLY]
	assert r.day_steps({**req, "status": "Sent"}, "2026-12-02") == []
	assert r.relevant_on(req, [date(2026, 12, 4), date(2026, 12, 3)])


def test_parse_days_list_range_and_week():
	assert r.parse_days(dates="2026-12-04, 2026-12-02,2026-12-02") == [date(2026, 12, 2), date(2026, 12, 4)]
	assert r.parse_days("2026-12-02", "2026-12-04") == [date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4)]
	assert r.parse_days("2026-12-04", "2026-12-02")[0] == date(2026, 12, 2)
	wk = r.parse_days(week_of="2026-12-03")  # a Thursday
	assert wk[0] == date(2026, 11, 30) and wk[0].weekday() == 0 and len(wk) == 7 and wk[-1] == date(2026, 12, 6)
	assert len(r.parse_days("2026-01-01", "2026-12-31")) == 31
	assert r.parse_days() == []


def test_product_line_in_plain_words():
	line = {"product_name": "Small stars", "flavour": "butter", "qty": 2, "weight_g": 12, "packaging_type": "Individual bag",
	        "pieces_per_pack": 2, "pack_count": 1, "label_needed": 1, "recipe_of": "Ritz cookie"}
	assert r.product_line(line) == "2 x Small stars (butter), 12 g, 2 pcs per pack, 1 packs, individual bag, label, use recipe of Ritz cookie"
	assert r.product_line({"item_name": "Cake", "qty": 1, "tray_size": "60 x 40 cm"}) == "1 x Cake, 60 x 40 cm"
	assert r.packaging_text({}) == ""


def test_conversion_summary():
	s = r.conversion_summary([
		{"status": "Converted", "total_cost": 10, "first_order_value": 1000},
		{"status": "Sent", "total_cost": 20},
		{"status": "Requested", "total_cost": 5},
	])
	assert (s["requests"], s["sent"], s["converted"], s["converted_pct"]) == (3, 2, 1, 50.0)
	assert s["cost"] == 35 and s["first_order_value"] == 1000 and s["cost_per_converted"] == 30.0
	assert r.conversion_summary([])["converted_pct"] == 0.0


def test_sample_request_doctype_names_itself_from_its_series():
	# without autoname Frappe ignores the naming_series field and gives random names (found on first deploy)
	import json
	from pathlib import Path
	p = Path(__file__).parent.parent / "happy_kitchen/hk_operations/doctype/sample_request/sample_request.json"
	d = json.loads(p.read_text())
	assert d["autoname"] == "naming_series:" and d["naming_rule"] == 'By "Naming Series" field'
	series = next(f for f in d["fields"] if f["fieldname"] == "naming_series")
	assert series["options"].startswith("SMP-")
