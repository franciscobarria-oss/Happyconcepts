"""Annual leave: at most 5 unused days carry into the next leave year (Francisco, 2026-12-01)."""

import frappe

from happy_kitchen.hk_operations.hr_rules import COMPANY_AL_CARRY_MAX
from happy_kitchen.hk_operations.team import ANNUAL_LEAVE


def execute():
	if frappe.db.exists("Leave Type", ANNUAL_LEAVE):
		frappe.db.set_value("Leave Type", ANNUAL_LEAVE, {"is_carry_forward": 1,
		                                                 "maximum_carry_forwarded_leaves": COMPANY_AL_CARRY_MAX})
