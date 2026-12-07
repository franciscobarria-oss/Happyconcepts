from datetime import date, datetime

from happy_kitchen.hk_operations import pay_sheet as p


def test_month_bounds():
	assert p.month_bounds("2026-10") == (date(2026, 10, 1), date(2026, 10, 31))
	assert p.month_bounds("2026-12") == (date(2026, 12, 1), date(2026, 12, 31))
	assert p.month_bounds("2026-02")[1] == date(2026, 2, 28)


def test_worked_hours_only_counts_month():
	c = [("IN", datetime(2026, 9, 30, 8)), ("OUT", datetime(2026, 9, 30, 12)),
	     ("IN", datetime(2026, 10, 1, 8)), ("OUT", datetime(2026, 10, 1, 12, 30)),
	     ("IN", datetime(2026, 10, 31, 9))]
	assert p.worked_hours(c, date(2026, 10, 1), date(2026, 10, 31)) == 4.5


def test_hourly_row():
	r = p.pay_row(p.HOURLY, hourly_rate=60, hours=10.5, ot_hours=2, ot_amount=180)
	assert r["basic"] == 630 and r["total"] == 810 and r["rate"] == 60


def test_monthly_row_ignores_hours():
	r = p.pay_row(p.MONTHLY, monthly_base=18000, hours=170, ot_amount=0)
	assert r["basic"] == 18000 and r["total"] == 18000


def test_contract_type_fallback():
	assert p.contract_type(None, 15000, 0) == p.MONTHLY
	assert p.contract_type("", 0, 55) == p.HOURLY
	assert p.contract_type(p.HOURLY, 15000, 0) == p.HOURLY


def test_problems():
	r = p.pay_row(p.HOURLY, hourly_rate=0, hours=0)
	assert p.problems(r) == ["No rate set", "No hours", "No bank account"]
	assert p.problems({**p.pay_row(p.MONTHLY, 100), "bank_ac_no": "x"}) == []


def test_mpf_normal_month():
	m = p.mpf(20000)
	assert m["mpf_employee"] == 1000 and m["mpf_employer"] == 1000 and m["mpf_note"] == ""


def test_mpf_cap_and_floor():
	assert p.mpf(50000)["mpf_employee"] == 1500 and p.mpf(50000)["mpf_employer"] == 1500
	low = p.mpf(5000)
	assert low["mpf_employee"] == 0 and low["mpf_employer"] == 250 and "7,100" in low["mpf_note"]
	assert p.mpf(7100)["mpf_employee"] == 355


def test_mpf_free_period():
	joined = date(2026, 10, 20)
	assert p.mpf(10000, joined, date(2026, 10, 31))["mpf_employee"] == 0   # free until 18 Nov
	assert p.mpf(10000, joined, date(2026, 11, 30))["mpf_note"].startswith("30-day")
	assert p.mpf(10000, joined, date(2026, 12, 31))["mpf_employee"] == 500


def test_row_net():
	r = p.pay_row(p.MONTHLY, monthly_base=20000)
	assert r["mpf_employee"] == 1000 and r["net"] == 19000


def test_paid_days_and_pro_rata():
	first, last = date(2026, 11, 1), date(2026, 11, 30)
	assert p.paid_days(first, last, date(2026, 11, 10)) == (21, 30)
	assert p.paid_days(first, last, date(2026, 11, 1)) == (30, 30)
	assert p.paid_days(first, last, date(2023, 1, 1), date(2026, 11, 17)) == (17, 30)
	assert p.pro_rata(28000, 21, 30) == 19600 and p.pro_rata(25000, 30, 30) == 25000
	r = p.pay_row(p.MONTHLY, monthly_base=28000, days=21, month_days=30)
	assert r["basic"] == 19600 and r["rate"] == 28000


def test_two_lines_one_mpf():
	pt = p.pay_row(p.HOURLY, hourly_rate=85, hours=40)
	ft = p.pay_row(p.MONTHLY, monthly_base=28000, days=21, month_days=30)
	rows = p.month_mpf_on_last([pt, ft], check_note="check MPF")
	assert rows[0]["mpf_employee"] == 0 and rows[0]["net"] == 3400
	assert rows[1]["mpf_employee"] == 1150 and "check MPF" in rows[1]["mpf_note"]
	both = p.combine(rows)
	assert both["total"] == 23000 and both["net"] == 21850 and len(both["lines"]) == 2


def test_mpf_free_period_from_first_clockin():
	first_in = date(2026, 10, 7)   # contract only starts 10 Nov
	assert p.mpf(11220, first_in, date(2026, 10, 31))["mpf_employee"] == 0
	assert p.mpf(19600, first_in, date(2026, 11, 30))["mpf_note"].startswith("30-day")


def test_unclosed_shifts_flagged_not_filled():
	d = datetime
	c = [("IN", d(2026, 10, 1, 9)), ("IN", d(2026, 10, 2, 9)), ("OUT", d(2026, 10, 2, 17)), ("IN", d(2026, 10, 3, 9))]
	assert p.unclosed_shifts(c, date(2026, 10, 1), date(2026, 10, 31)) == 2
	assert p.worked_hours(c, date(2026, 10, 1), date(2026, 10, 31)) == 8
	assert "2 shifts with no clock-out" in p.problems({"rate": 1, "bank_ac_no": "x", "type": p.HOURLY, "hours": 8, "no_clockout": 2})
