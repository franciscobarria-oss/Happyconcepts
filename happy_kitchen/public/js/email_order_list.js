// Email Order list (Figma "21 · Email orders queue"): the status pill colours of the design.
// Needs review / Failed are the ones a person must open (amber), Revised and the quiet states are
// grey, Order confirmed / Done by hand are green. Only presentation: status, sender and received
// time come from the record, the filters are the standard Status and Sender email filters.
(function () {
	const settings = (frappe.listview_settings["Email Order"] = frappe.listview_settings["Email Order"] || {});
	["status", "sender_email"].forEach((f) => {
		settings.add_fields = settings.add_fields || [];
		if (!settings.add_fields.includes(f)) settings.add_fields.push(f);
	});
	const COLOUR = {
		"Needs review": "orange", Failed: "orange", Revised: "gray", New: "gray", "Draft order": "gray", Ignored: "gray",
		"Order confirmed": "green", "Done by hand": "green",
	};
	settings.get_indicator = function (doc) {
		return [__(doc.status), COLOUR[doc.status] || "gray", "status,=," + doc.status];
	};
	settings.hide_name_column = true;
})();
