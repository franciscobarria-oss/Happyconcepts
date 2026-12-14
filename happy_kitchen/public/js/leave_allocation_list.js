// Leave Allocation list: a button to the Staff Leave page (today's balances per person).
(function () {
	const settings = (frappe.listview_settings["Leave Allocation"] = frappe.listview_settings["Leave Allocation"] || {});
	const onload = settings.onload;
	settings.onload = function (listview) {
		if (onload) onload.call(this, listview);
		if (frappe.user.has_role(["HR Manager", "System Manager"])) {
			listview.page.add_inner_button(__("Staff balances"), () => frappe.set_route("staff-leave"));
		}
	};
})();
