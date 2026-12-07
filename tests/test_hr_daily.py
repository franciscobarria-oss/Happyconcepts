from datetime import date, datetime, time, timedelta

from happy_kitchen.hk_operations import hr_daily as h

D = date(2026, 12, 1)


def at(hh, mm=0, day=D):
	return datetime(day.year, day.month, day.day, hh, mm)


def test_as_time():
	assert h.as_time(timedelta(hours=7)) == time(7, 0)
	assert h.as_time("11:00:00") == time(11, 0)
	assert h.as_time("07:30") == time(7, 30)


def test_shift_window_and_overnight():
	assert h.shift_window(D, "07:00:00", "16:00:00") == (at(7), at(16))
	s, e = h.shift_window(D, "22:00:00", "06:00:00")
	assert e == at(6, day=date(2026, 12, 2)) and h.shift_hours("22:00:00", "06:00:00") == 8
	assert h.shift_hours(timedelta(hours=7), timedelta(hours=16)) == 9


def test_missing_needs_the_grace_first():
	s, e = h.shift_window(D, "07:00:00", "15:00:00")
	assert h.attendance_state(s, e, [], at(7, 9))["state"] == h.UPCOMING
	r = h.attendance_state(s, e, [], at(8, 15))
	assert r["state"] == h.MISSING and r["minutes_late"] == 75


def test_clocked_in_and_done():
	s, e = h.shift_window(D, "07:00:00", "15:00:00")
	assert h.attendance_state(s, e, [("IN", at(7, 2))], at(8, 15))["state"] == h.IN
	r = h.attendance_state(s, e, [("OUT", at(15, 1)), ("IN", at(7, 2))], at(16))
	assert r["state"] == h.DONE and r["out_time"] == at(15, 1)


def test_clock_in_for_another_day_does_not_count():
	s, e = h.shift_window(D, "07:00:00", "15:00:00")
	yesterday = [("IN", at(7, 0, date(2026, 11, 30))), ("OUT", at(15, 0, date(2026, 11, 30)))]
	assert h.attendance_state(s, e, yesterday, at(8, 15))["state"] == h.MISSING


def test_early_clock_in_inside_the_window_counts():
	s, e = h.shift_window(D, "07:00:00", "15:00:00")
	assert h.attendance_state(s, e, [("IN", at(6, 30))], at(8, 0))["state"] == h.IN


def test_overnight_clock_out_next_morning():
	s, e = h.shift_window(D, "22:00:00", "06:00:00")
	logs = [("IN", at(21, 55)), ("OUT", at(6, 2, date(2026, 12, 2)))]
	assert h.attendance_state(s, e, logs, at(7, 0, date(2026, 12, 2)))["state"] == h.DONE


def test_order_and_counts():
	rows = [{"state": h.IN, "start": at(7), "name": "Brian"}, {"state": h.MISSING, "start": at(11), "name": "Zi"},
	        {"state": h.DONE, "start": at(7), "name": "Ann"}, {"state": h.UPCOMING, "start": at(11), "name": "Yu"}]
	assert [r["name"] for r in h.order_rows(rows)] == ["Zi", "Ann", "Brian", "Yu"]
	assert h.counts(rows) == {"scheduled": 4, "clocked_in": 2, "missing": 1}


def test_days_in():
	assert h.days_in(date(2026, 11, 30), date(2026, 12, 6), date(2026, 12, 1), date(2026, 12, 1)) == 1
	assert h.days_in(date(2026, 11, 30), date(2026, 12, 6), date(2026, 12, 5), date(2026, 12, 9)) == 2
	assert h.days_in(date(2026, 11, 30), date(2026, 12, 6), date(2026, 12, 8), date(2026, 12, 9)) == 0
