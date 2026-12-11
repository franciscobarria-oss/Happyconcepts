"""Runs once after `bench install-app happy_kitchen`.

Frappe marks every patch in patches.txt as already run on a fresh install, so a fresh site only
gets what after_install does. INSTALL_PATCHES therefore lists every post_model_sync patch
(tests/test_install.py checks this); each one is idempotent and also runs as a patch on existing sites."""

import importlib

INSTALL_PATCHES = [
	"happy_kitchen.patches.base_setup",
	"happy_kitchen.patches.supplier_moq_fields",
	"happy_kitchen.patches.item_recipe_link_fields",
	"happy_kitchen.patches.stock_take_defaults",
	"happy_kitchen.patches.wastage_receiving_setup",
	"happy_kitchen.patches.team_fields",
	"happy_kitchen.patches.team_setup",
	"happy_kitchen.patches.theme_defaults",
	"happy_kitchen.patches.labels_setup",
	"happy_kitchen.patches.label_design_defaults",
	"happy_kitchen.patches.date_tracking_setup",
	"happy_kitchen.patches.supplier_sku_fields",
	"happy_kitchen.patches.gmail_orders_setup",
	"happy_kitchen.patches.revise_order_fields",
	"happy_kitchen.patches.encryption_key_setup",
	"happy_kitchen.patches.gmail_extra_senders",
	"happy_kitchen.patches.gmail_skip_reply_senders",
	"happy_kitchen.patches.current_purchase_flag",
	"happy_kitchen.patches.labels_optional",
	"happy_kitchen.patches.po_price_fields",
	"happy_kitchen.patches.daily_overview_fields",
	"happy_kitchen.patches.customer_order_names",
	"happy_kitchen.patches.compliance_setup",
	"happy_kitchen.patches.item_list_columns",
	"happy_kitchen.patches.continuous_fields",
	"happy_kitchen.patches.hr_fields",
	"happy_kitchen.patches.hr_setup",
	"happy_kitchen.patches.hr_templates_fix",
	"happy_kitchen.patches.sales_order_sample_field",
	"happy_kitchen.patches.auto_complete_email_orders_on",
	"happy_kitchen.patches.food_safety_checklists",
	"happy_kitchen.patches.holiday_list_assignments",
	"happy_kitchen.patches.hr_original_start",
	"happy_kitchen.patches.hr_sh_adjust",
	"happy_kitchen.patches.hr_al_carry",
	"happy_kitchen.patches.hr_prior_hourly_rate",
	"happy_kitchen.patches.label_templates_setup",
]


def after_install():
	for path in INSTALL_PATCHES:
		importlib.import_module(path).execute()
	# install-app doesn't run after_migrate, so create the Custom HTML Blocks now too
	from happy_kitchen.setup import blocks

	blocks.sync()
