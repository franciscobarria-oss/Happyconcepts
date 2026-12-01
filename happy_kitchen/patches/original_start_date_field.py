from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def execute():
	"""Employee: original start date, for staff who joined before the takeover and signed new contracts.
	Years of service (legal annual leave scale, sick-day rate) count from it."""
	create_custom_fields({"Employee": [{
		"fieldname": "hk_original_start_date", "label": "Original Start Date", "fieldtype": "Date",
		"insert_after": "date_of_joining", "no_copy": 1,
		"description": "Only if the person worked here before the new contract. Years of service count from this date."}]},
		update=True)
