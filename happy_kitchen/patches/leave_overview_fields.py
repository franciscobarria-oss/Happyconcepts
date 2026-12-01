"""Employee: typed-in statutory holidays taken (blank = assume every holiday that has passed). Idempotent."""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def execute():
	create_custom_fields({"Employee": [{
		"fieldname": "hk_sh_taken", "label": "Statutory Holidays Taken", "fieldtype": "Data",
		"insert_after": "hk_original_start_date", "no_copy": 1,
		"description": "This leave year. Blank = every statutory holiday that has passed is counted as taken."}]},
		update=True)
