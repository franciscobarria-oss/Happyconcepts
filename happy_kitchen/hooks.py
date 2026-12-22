app_name = "happy_kitchen"
app_title = "Happy Kitchen"
app_publisher = "Happy Concepts"
app_description = "Recipes, costing, kitchen screens, stock take, team and labels for Happy Concepts"
app_email = "francisco.barria@gmail.com"
app_license = "mit"

required_apps = ["erpnext", "hrms"]

after_install = "happy_kitchen.setup.install.after_install"
# Custom HTML Blocks are kept as files in happy_kitchen/blocks/ and upserted on every migrate.
after_migrate = [
	"happy_kitchen.setup.blocks.sync",
	"happy_kitchen.setup.blocks.place",  # "HK Sales" on top of the Selling workspace
	"happy_kitchen.patches.encryption_key_setup.ensure_key",
	"happy_kitchen.setup.desk_layout.apply",  # hides the standard desktop icons: the desk is ten workspaces
]

# Desk-wide CSS/JS. /assets is served with a long cache lifetime and these files are not
# bundled, so each URL carries ?v=<_HK_ASSET_VERSION>.
# Bump _HK_ASSET_VERSION whenever any file listed in app_include_css / app_include_js changes.
_HK_ASSET_VERSION = "0.4.11"
# Happy Concepts desk theme: always loaded, only active under html.hk-theme, which
# hk_theme.js sets from boot (Recipe Settings > "Happy Concepts desk theme", see theme.py).
_APP_CSS = ["css/hk_theme.css", "css/hk_tablet.css", "css/hr_design.css"]
_APP_JS = [
	"js/hk_device.js",  # desktop / tablet / phone class on <html>
	"js/hk_tablet.js",  # tablet top tab bar (Today / Production / Orders / Stock / More)
	"js/hk_theme.js",  # theme switch, EN / 中 toggle, sidebar and workspace text through __()
	"js/hk_replace_ingredient.js",  # "Replace in recipes" dialog, used by the Recipe and Item forms
]


def _asset(path):
	return f"/assets/happy_kitchen/{path}?v={_HK_ASSET_VERSION}"


app_include_css = [_asset(p) for p in _APP_CSS]
app_include_js = [_asset(p) for p in _APP_JS]

boot_session = "happy_kitchen.theme.boot_session"

# Form scripts live in public/js and are attached here (no Client Scripts in the database).
doctype_js = {
	"Supplier": "public/js/supplier.js",
	"Purchase Order": "public/js/purchase_order.js",
	"Item": "public/js/item.js",
	"Purchase Receipt": "public/js/purchase_receipt.js",
	"Employee": "public/js/employee.js",
	"Sales Order": "public/js/sales_order.js",
	"Gmail Settings": "public/js/gmail_settings.js",
	"Email Order": "public/js/email_order.js",
	"Sample Request": "public/js/sample_request.js",
	"Delivery Note": "public/js/delivery_note.js",
}

# Draft / Confirmed / Completed badge on the Sales Order list and form (hk_operations/order_stage.py)
doctype_list_js = {
	"Item": "public/js/item_list.js",
	"Sales Order": "public/js/sales_order_list.js",
	"Sample Request": "public/js/sample_request_list.js",
	"Delivery Note": "public/js/delivery_note_list.js",
	"Leave Allocation": "public/js/leave_allocation_list.js",
}

jinja = {
	"methods": [
		"happy_kitchen.recipe_management.utils.get_recipe_branding",
		"happy_kitchen.hk_compliance.scoring.limits_text",  # HK Checklist Record print format
	],
}

doc_events = {
	"Leave Application": {"validate": "happy_kitchen.hk_operations.hr_api.leave_application_validate"},
	"Item": {
		"validate": [
			"happy_kitchen.hk_operations.sku_api.item_validate",
			"happy_kitchen.hk_operations.current_flag_api.item_validate",
			"happy_kitchen.hk_operations.list_price_api.item_validate",
		],
		"on_update": "happy_kitchen.recipe_management.doctype.recipe.recipe.recost_recipes_for_item_weight",
	},
	"Item Price": {
		"after_delete": "happy_kitchen.hk_operations.list_price_api.item_price_changed",
		"on_update": [
			"happy_kitchen.recipe_management.doctype.recipe.recipe.recost_recipes_for_item",
			"happy_kitchen.hk_operations.list_price_api.item_price_changed",
		],
	},
	"Employee": {
		"validate": ["happy_kitchen.hk_operations.team_api.employee_validate",
		             "happy_kitchen.hk_operations.hr_api.employee_validate"],
		"on_update": "happy_kitchen.hk_operations.team_api.employee_on_update",
	},
	"Sales Order": {
		# one Label Job per line (see hk_operations/labels.py)
		"on_submit": ["happy_kitchen.hk_operations.labels.on_sales_order_submit",
		              "happy_kitchen.hk_operations.sample_request_api.on_sales_order_submit"],
		"on_cancel": "happy_kitchen.hk_operations.labels.on_sales_order_cancel",
		# a change to the items after the order came from an email, or after it was submitted, is kept in Order Revision
		"validate": "happy_kitchen.hk_operations.revisions_api.track",
		"before_update_after_submit": "happy_kitchen.hk_operations.revisions_api.track",
	},
	"Purchase Order": {
		"validate": "happy_kitchen.hk_operations.purchasing.validate_purchase_order",
		"before_submit": "happy_kitchen.hk_operations.purchasing.before_submit_purchase_order",
	},
}

scheduler_events = {
	"daily": ["happy_kitchen.recipe_management.doctype.recipe.recipe.recost_recipes",
	          "happy_kitchen.hk_operations.continuous_api.scheduled_check",
	          "happy_kitchen.hk_operations.hr_api.scheduled_allocation",
	          "happy_kitchen.hk_operations.order_stage_api.auto_complete_due",
	          "happy_kitchen.recipe_management.document_reader.clean_old",
	          "happy_kitchen.hk_operations.sample_request_api.scheduled_refresh"],
	"cron": {"*/15 * * * *": [
		"happy_kitchen.hk_operations.gmail_orders.scheduled_fetch",
		"happy_kitchen.hk_compliance.api.scheduled_runs",  # Kitchen Checks: due runs, overdue alerts
	]},
}
