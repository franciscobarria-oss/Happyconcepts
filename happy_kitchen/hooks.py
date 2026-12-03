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
_HK_ASSET_VERSION = "0.4.7"
# Happy Concepts desk theme: always loaded, only active under html.hk-theme, which
# hk_theme.js sets from boot (Recipe Settings > "Happy Concepts desk theme", see theme.py).
_APP_CSS = ["css/hk_theme.css", "css/hk_tablet.css", "css/hr_design.css"]
_APP_JS = [
	"js/hk_device.js",  # desktop / tablet / phone class on <html>
	"js/hk_tablet.js",  # tablet top tab bar (Today / Production / Orders / Stock / More)
	"js/hk_theme.js",  # theme switch, EN / 中 toggle, sidebar and workspace text through __()
	"js/hk_roster_link.js",  # HR menu "Roster": same tab, scroll to the roster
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
}

# Draft / Confirmed / Completed badge on the Sales Order list and form (hk_operations/order_stage.py)
doctype_list_js = {
	"Item": "public/js/item_list.js",
	"Sales Order": "public/js/sales_order_list.js",
	"Leave Allocation": "public/js/leave_allocation_list.js",
