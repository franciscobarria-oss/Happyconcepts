from happy_kitchen.hk_operations import leaver as lv


def test_daily_wage():
	assert lv.daily_wage(monthly_base=15000) == round(15000 * 12 / 365, 2)
	assert lv.daily_wage(hourly_rate=80, hours_per_day=8) == 640
	assert lv.daily_wage() == 0.0


def test_settle_with_wage():
	r = lv.settle(6, 2, 3, 0, 500, 12000)
	assert r["lines"][0]["days"] == 5 and r["lines"][0]["amount"] == 2500
	assert r["lines"][1]["days"] == 0
	assert r["leave_estimate"] == 2500 and r["total_estimate"] == 14500


def test_settle_negative_leave_is_not_paid_back():
	r = lv.settle(2, 0, 5, 0, 500, 1000)
	assert r["lines"][0]["days"] == -3 and r["lines"][0]["amount"] == 0
	assert r["total_estimate"] == 1000


def test_settle_without_wage_has_no_money_lines():
	r = lv.settle(4, 0, 1, 1, 0, 900)
	assert r["lines"][0]["amount"] is None and r["leave_estimate"] is None and r["total_estimate"] == 900
