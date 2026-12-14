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


def test_leave_year():
	assert h.leave_year(D(2027, 3, 31)) == (D(2026, 4, 1), D(2027, 3, 31))
	assert h.leave_year(D(2027, 4, 1)) == (D(2027, 4, 1), D(2028, 3, 31))


def test_company_annual_leave_pro_rata():
	for joined, days in [(D(2026, 4, 1), 10), (D(2026, 9, 7), 5.64), (D(2026, 11, 1), 4.14),
	                     (D(2026, 11, 10), 3.89), (D(2026, 12, 1), 3.32)]:
		assert h.company_annual_leave(joined, D(2026, 12, 1)) == (joined, D(2027, 3, 31), days)


def test_company_annual_leave_later_years():
	assert h.company_annual_leave(D(2026, 11, 10), D(2027, 4, 1)) == (D(2027, 4, 1), D(2028, 3, 31), 10)
	assert h.company_annual_leave(D(2026, 4, 1), D(2036, 4, 1))[2] == 14  # never below the EO scale
	assert h.company_annual_leave(D(2026, 12, 2), D(2026, 12, 1)) is None


def test_round_days():
	for x, want in [(3.25, 3), (3.26, 4), (3, 3), (3.9, 4), (5.644, 6), (4.137, 4)]:
		assert h.round_days(x) == want


def test_accrued_to_the_leave_date():
	assert h.accrued_annual_leave(D(2026, 4, 1), D(2026, 12, 1)) == 6.71
	assert h.accrued_annual_leave(D(2026, 4, 1), D(2027, 2, 1)) == 8.41
	assert h.accrued_annual_leave(D(2026, 12, 1), D(2026, 11, 30)) == 0


def test_accrual_sheet_7_dec():
	on = D(2026, 12, 7)
	assert h.accrued_annual_leave(D(2026, 4, 1), on) == 6.88
	assert h.accrued_annual_leave(D(2026, 9, 7), on) == 2.52
	for joined in (D(2026, 11, 1), D(2026, 11, 10), D(2026, 12, 1)):  # under 3 months
		assert h.accrued_annual_leave(joined, on) == 0
	assert h.accrued_annual_leave(D(2026, 9, 7), D(2026, 12, 6)) == 0
	assert h.accrued_annual_leave(D(2026, 9, 7), D(2026, 12, 7)) == 2.52  # 3 months complete
	assert h.accrued_annual_leave(D(2026, 4, 1), D(2026, 11, 18)) == 6.36


def test_accrual_shortfall():
	joined, feb = D(2026, 4, 1), D(2027, 2, 1)
	assert h.accrual_shortfall(joined, [(feb, 8.41)], feb) is None
	assert h.accrual_shortfall(joined, [(feb, 10)], feb) == (feb, 8.41, 10)
	assert h.accrual_shortfall(joined, [(feb, 13.41)], feb, carried=5) is None
	assert h.accrual_shortfall(joined, [(feb, 15)], feb, carried=5) == (feb, 13.41, 15)
	dec = D(2026, 12, 1)
	assert h.accrual_shortfall(joined, [(feb, 8), (dec, 1.5)], dec) == (feb, 8.41, 9.5)


def test_original_start_day_counts_service():
	joined, old = D(2026, 4, 1), D(2020, 6, 24)
	assert h.service_start(joined) == joined and h.service_start(joined, old) == old
	assert h.company_annual_leave(joined, D(2026, 12, 1), old) == (joined, D(2027, 3, 31), 11)
	assert h.company_annual_leave(joined, D(2026, 12, 1))[2] == 10
	lines = h.entitlements("Monthly", None, joined, D(2026, 5, 1), "Full-time", old)
	assert "Sick days earned: 4 a month (up to 120)" in lines and "Statutory holiday pay: yes" in lines
