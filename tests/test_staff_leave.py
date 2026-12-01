from datetime import date

import pytest

from happy_kitchen.hk_operations import staff_leave as s

D = date


def test_groups():
	assert s.group_of("Active", "Full-time", None) == "ft"
	assert s.group_of("Active", "Part-time", "Reached") == "pt"
	assert s.group_of("Active", None, "Reached") == "pt"
	assert s.group_of("Active", "Part-time", "Below") is None
	assert s.group_of("Left", "Full-time", None) == "inactive"


def test_sh_left():
	days = [D(2026, 10, 1), D(2026, 12, 25), D(2027, 3, 29), D(2027, 4, 5)]
	today = D(2026, 12, 1)
	assert s.sh_left(days, D(2026, 4, 1), today) == 2
	assert s.sh_left(days, D(2027, 1, 1), today) == 1
	assert s.sh_left(days, D(2026, 4, 1), today, 1) == 3
	assert s.sh_left(days, D(2026, 4, 1), today, -5) == 0


def test_new_allocation():
	assert s.new_allocation(10, 10, 8.5) == 8.5
	assert s.new_allocation(4, 8, 9) == 5  # 4 carried forward stay
	with pytest.raises(ValueError):
		s.new_allocation(4, 8, 3)
