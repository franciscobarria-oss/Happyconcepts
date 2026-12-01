"""Employee "Original Starting Day": service honoured from before the new contract. Idempotent."""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

FIELDS = {
	"Employee": [
		{"fieldname": "hk_original_start_date", "label": "Original Starting Day", "fieldtype": "Date",
		 "insert_after": "date_of_joining",
		 "description": "Only for staff who joined before the new contract. Years of service count from this day."},
	],
}


def execute():
	create_custom_fields(FIELDS, update=True)
