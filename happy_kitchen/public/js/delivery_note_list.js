// Delivery Note list (Figma "Delivery notes"): To Bill green, Completed grey, Return orange.
(function () {
	const settings = (frappe.listview_settings["Delivery Note"] = frappe.listview_settings["Delivery Note"] || {});
	const erpnext_indicator = settings.get_indicator;
	["status", "customer_name", "po_no", "posting_date"].forEach((f) => {
		settings.add_fields = settings.add_fields || [];
		if (!settings.add_fields.includes(f)) settings.add_fields.push(f);
	});
	settings.get_indicator = function (doc) {
		if (doc.docstatus === 1 && doc.status === "To Bill") return [__("To Bill"), "green", "status,=,To Bill"];
		if (doc.docstatus === 1 && doc.status === "Completed") return [__("Completed"), "gray", "status,=,Completed"];
		return erpnext_indicator ? erpnext_indicator(doc) : undefined;
	};
})();
