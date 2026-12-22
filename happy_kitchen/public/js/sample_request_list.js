// Sample Request list: coloured stage badge and a button to the A4 sample sheet.
frappe.listview_settings["Sample Request"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colour = { "Requested": "orange", "Confirmed": "green", "Made internally": "gray", "Sent": "green",
			"Feedback received": "green", "Converted": "green", "Declined": "gray", "Resend": "orange" }[doc.status] || "gray";
		return [__(doc.status), colour, "status,=," + doc.status];
	},
	onload(list) {
		list.page.add_inner_button(__("Sample sheet (print A4)"), () => {
			window.open(`/api/method/happy_kitchen.hk_operations.sample_sheet.sheet?week_of=${frappe.datetime.get_today()}`);
		});
	},
};
