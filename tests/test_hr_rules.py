from datetime import date

from happy_kitchen.hk_operations import hr_rules as h

D = date


def test_full_years_and_sick_rate():
	assert h.full_years(D(2025, 3, 10), D(2026, 3, 9)) == 0
	assert h.full_years(D(2025, 3, 10), D(2026, 3, 10)) == 1
	assert h.sick_days_per_month(D(2025, 3, 10), D(2026, 3, 9)) == 2
	assert h.sick_days_per_month(D(2025, 3, 10), D(2026, 3, 10)) == 4


def test_sick_cap():
	assert h.sick_days_to_add(D(2020, 1, 1), D(2026, 1, 1), 100) == 4
	assert h.sick_days_to_add(D(2020, 1, 1), D(2026, 1, 1), 118) == 2
	assert h.sick_days_to_add(D(2020, 1, 1), D(2026, 1, 1), 120) == 0
	assert h.sick_days_to_add(D(2020, 1, 1), D(2026, 1, 1), 5, continuous=False) == 0


def test_sick_days_need_a_completed_month():
	assert not h.month_completed(D(2026, 10, 2), D(2026, 11, 1))
	assert h.month_completed(D(2026, 10, 1), D(2026, 11, 1))
	assert h.month_completed(D(2025, 12, 15), D(2026, 1, 1)) is False
	assert h.month_completed(D(2025, 12, 1), D(2026, 1, 1))
	assert h.sick_days_to_add(D(2026, 10, 2), D(2026, 11, 1), 0) == 0
	assert h.sick_days_to_add(D(2026, 10, 1), D(2026, 11, 1), 0) == 2


def test_continuous_rule():
	assert h.is_continuous(h.MONTHLY, None)
	assert not h.is_continuous(h.HOURLY, "Close")
	assert h.is_continuous(h.HOURLY, "Reached")


def test_annual_leave():
	assert h.annual_leave_entitlement(D(2025, 1, 1), D(2025, 12, 31)) == 0
	assert h.annual_leave_entitlement(D(2025, 1, 1), D(2026, 1, 1)) == 7
	assert h.annual_leave_entitlement(D(2017, 1, 1), D(2026, 1, 1)) == 14
	assert h.annual_leave_entitlement(D(2017, 1, 1), D(2026, 1, 1), continuous=False) == 0


def test_add_months_clamps_month_end():
	assert h.add_months(D(2026, 11, 30), 3) == D(2027, 2, 28)
	assert h.add_months(D(2023, 11, 30), 3) == D(2024, 2, 29)


def test_holiday_pay_needs_three_months():
	assert not h.holiday_pay_qualifies(D(2026, 9, 1), D(2026, 11, 30))
	assert h.holiday_pay_qualifies(D(2026, 9, 1), D(2026, 12, 1))
	assert not h.holiday_pay_qualifies(D(2020, 1, 1), D(2026, 1, 1), continuous=False)


def test_mpf_and_substitute_dates():
	assert h.mpf_enrol_due(D(2026, 11, 1)) == D(2026, 12, 31)
	assert h.mpf_enrol_due(None) is None
	assert h.substitute_deadline(D(2026, 12, 25)) == D(2027, 2, 23)


def test_entitlement_lines():
	assert "Not on a continuous" in h.entitlements(h.HOURLY, "Below", D(2026, 1, 1), D(2026, 11, 17))[0]
	lines = h.entitlements(h.MONTHLY, None, D(2026, 1, 1), D(2026, 11, 17))
	assert lines[0].startswith("Annual leave: starts after 12 months")
	assert "2 a month" in lines[1]
	assert h.entitlements(h.MONTHLY, None, None, D(2026, 11, 17)) == []


def test_reminders():
	today = D(2026, 11, 17)
	emp = {"joined": D(2026, 10, 10), "cert_expiry": D(2026, 12, 1), "visa_expiry": D(2027, 6, 1),
	       "probation_end": D(2026, 11, 10), "mpf_member_no": None}
	r = h.reminders(emp, today)
	assert [x["kind"] for x in r] == ["probation", "cert"]  # MPF due 2026-12-09 is 22 days away, outside 14
	emp["joined"] = D(2026, 9, 20)  # due 2026-11-19
	assert [x["kind"] for x in h.reminders(emp, today)][-1] == "mpf" or "mpf" in [x["kind"] for x in h.reminders(emp, today)]
	emp["mpf_member_no"] = "X1"
	assert "mpf" not in [x["kind"] for x in h.reminders(emp, today)]


def test_company_leave_year_and_pro_rata():
	assert h.leave_year(D(2026, 12, 1)) == (D(2026, 4, 1), D(2027, 3, 31))
	assert h.leave_year(D(2027, 4, 1)) == (D(2027, 4, 1), D(2028, 3, 31))
	assert h.policy_annual_leave(D(2026, 4, 1), D(2026, 12, 1)) == (D(2026, 4, 1), D(2027, 3, 31), 10)
	assert h.policy_annual_leave(D(2026, 9, 7), D(2026, 12, 1))[2] == 5.5
	assert h.policy_annual_leave(D(2026, 11, 1), D(2026, 12, 1))[2] == 4
	assert h.policy_annual_leave(D(2026, 11, 10), D(2026, 12, 1))[2] == 4
	assert h.policy_annual_leave(D(2026, 12, 1), D(2026, 12, 1))[2] == 3.5
	assert h.policy_annual_leave(D(2010, 1, 1), D(2026, 12, 1))[2] == 14


def test_round_half_day():
	assert [h.round_half_day(x) for x in (3.25, 3.26, 3.75, 3.76)] == [3, 3.5, 3.5, 4]


def test_cap_to_leave_date_and_original_start():
	assert h.policy_annual_leave(D(2026, 4, 1), D(2027, 2, 1), leave_on=D(2027, 2, 1))[2] == 8.5
	# joined before the takeover: new contract 1/4/2026, original start 2018 -> legal scale 13 days
	assert h.policy_annual_leave(D(2026, 4, 1), D(2026, 12, 1), D(2018, 5, 1))[2] == 13
