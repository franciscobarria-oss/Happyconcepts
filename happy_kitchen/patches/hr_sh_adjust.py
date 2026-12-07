"""Hidden Employee fields holding the manual correction of statutory holidays left. Idempotent."""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

FIELDS = {
	"Employee": [
		{"fieldname": "hk_sh_adjust", "label": "Statutory Holiday Correction", "fieldtype": "Float",
		 "insert_after": "hk_entitlements", "hidden": 1, "read_only": 1, "no_copy": 1},
		{"fieldname": "hk_sh_adjust_year", "label": "Statutory Holiday Correction Year", "fieldtype": "Int",
		 "insert_after": "hk_sh_adjust", "hidden": 1, "read_only": 1, "no_copy": 1},
	],
}


def execute():
	create_custom_fields(FIELDS, update=True)
