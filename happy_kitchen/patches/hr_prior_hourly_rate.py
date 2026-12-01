"""Employee "Earlier Part-time Hourly Rate" (pay level): the pay sheet pays hours before the
monthly contract at this rate. Idempotent."""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

FIELDS = {
	"Employee": [
		{"fieldname": "hk_prior_hourly_rate", "label": "Earlier Part-time Hourly Rate", "fieldtype": "Currency",
		 "permlevel": 1, "insert_after": "hk_hourly_rate", "no_copy": 1,
		 "description": "Only for staff who moved from part-time to monthly: hours before the Date of Joining are paid at this rate."},
	],
}


def execute():
	create_custom_fields(FIELDS, update=True)
