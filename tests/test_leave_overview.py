from datetime import date

import pytest

from happy_kitchen.hk_operations import leave_overview as lo
from happy_kitchen.hk_operations.team import HOLIDAYS

D = date


def test_filters():
	f = lo.in_filter
	assert f("Full-time", "Active", "Full-time", False, None)
	assert not f("Full-time", "Left", "Full-time", False, None)
	assert f("Inactive", "Left", "Full-time", False, None)
	assert not f("Inactive", "Active", "Full-time", False, None)
	assert f("Part-time (468 reached)", "Active", None, True, "Reached")
	assert not f("Part-time (468 reached)", "Active", None, True, "Close")
	assert not f("Part-time (468 reached)", "Active", "Full-time", True, "Reached")
	assert f("Active - all", "Active", None, True, "Below")


def test_statutory_holidays_from_start():
	ys, ye = D(2026, 4, 1), D(2027, 3, 31)
	full = lo.statutory_holidays(HOLIDAYS, ys, ye)
	assert full[0] == "2026-04-05" and full[-1] == "2027-03-29" and len(full) == 16
	late = lo.statutory_holidays(HOLIDAYS, ys, ye, D(2026, 12, 1))
	assert late == ["2026-12-25", "2026-12-26", "2027-01-01", "2027-02-06", "2027-02-08", "2027-02-09", "2027-03-29"]


def test_sh_counts_assume_taken_to_date():
	c = lo.sh_counts(HOLIDAYS, D(2026, 4, 1), D(2027, 3, 31), D(2026, 12, 1), D(2026, 12, 1))
	assert (c["entitled"], c["passed"], c["taken"], c["balance"]) == (7, 0, 0, 7)
	c = lo.sh_counts(HOLIDAYS, D(2026, 4, 1), D(2027, 3, 31), D(2026, 4, 1), D(2026, 12, 1))
	assert c["passed"] == 9 and c["taken"] == 9
	c = lo.sh_counts(HOLIDAYS, D(2026, 4, 1), D(2027, 3, 31), D(2026, 4, 1), D(2026, 12, 1), taken_override=7)
	assert c["taken"] == 7 and c["balance"] == c["entitled"] - 7


def test_valid_amount():
	assert lo.valid_amount("5.5") == 5.5
	for bad in (-1, 400, "x"):
		with pytest.raises((ValueError, TypeError)):
			lo.valid_amount(bad)
