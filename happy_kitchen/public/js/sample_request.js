// Sample Request form: next-step buttons and the printable sample invoice.
frappe.ui.form.on("Sample Request", {
	refresh(frm) {
		if (frm.is_new()) return;
		const next = { "Requested": "Confirmed", "Confirmed": "Made internally", "Made internally": "Sent",
			"Sent": "Feedback received" }[frm.doc.status];
		if (next && frappe.user.has_role(["Sales Manager", "System Manager", "Stock Manager"])) {
			frm.add_custom_button(__("Move to {0}", [__(next)]), () => {
				frm.set_value("status", next);
				if (next === "Sent" && !frm.doc.sent_on) frm.set_value("sent_on", frappe.datetime.get_today());
				frm.save();
			}).addClass("btn-primary");
		}
		frm.add_custom_button(__("Print sample invoice"), () => {
			window.open(`/printview?doctype=Sample%20Request&name=${encodeURIComponent(frm.doc.name)}&format=HK%20Sample%20Invoice&trigger_print=0`);
		}, __("Print"));
		frm.add_custom_button(__("Sample sheet"), () => {
			const d = frm.doc.sample_date || frappe.datetime.get_today();
			window.open(`/api/method/happy_kitchen.hk_operations.sample_sheet.sheet?week_of=${d}`);
		}, __("Print"));
	},
});
