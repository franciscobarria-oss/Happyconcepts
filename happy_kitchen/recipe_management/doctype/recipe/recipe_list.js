frappe.listview_settings["Recipe"] = {
	add_fields: ["recipe_type", "status", "missing_price_count"],
	// Figma "Recipes": status pill (Active green, Draft / Archived grey); the type stays in the label.
	get_indicator(doc) {
		const type = __(doc.recipe_type || "");
		const colour = { Active: "green", Draft: "gray", Archived: "gray" }[doc.status] || "gray";
		return [`${__(doc.status || "")} · ${type}`, colour, "status,=," + doc.status];
	},
	onload(listview) {
		listview.page.add_inner_button(__("Finished Products"), () =>
			listview.filter_area.clear().then(() => listview.filter_area.add([["Recipe", "recipe_type", "=", "Finished Product"]]))
		);
		listview.page.add_inner_button(__("Batch Preparations"), () =>
			listview.filter_area.clear().then(() => listview.filter_area.add([["Recipe", "recipe_type", "=", "Batch Preparation"]]))
		);
		listview.page.add_inner_button(__("Recipe Components"), () =>
			listview.filter_area.clear().then(() => listview.filter_area.add([["Recipe", "recipe_type", "=", "Recipe Component"]]))
		);
	},
};
