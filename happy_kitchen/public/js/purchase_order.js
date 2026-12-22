// Purchase Order MOQ hints. The server enforces the same rules (hk_operations/purchasing.py):
// quantities must be whole multiples of Item "Order in Multiples Of" (blocks save), and the order
// must reach Supplier "Minimum Order Amount" before submit. Here we only warn early on save.
frappe.ui.form.on("Purchase Order", {
	refresh(frm) {
		hk_po_min_banner(frm);
		if (frm.doc.docstatus !== 1 || frm.doc.per_received >= 100 || ["Closed", "On Hold"].includes(frm.doc.status)) return;
		frm.add_custom_button(__("Receive Delivery"), () => frappe.set_route("receive-delivery", frm.doc.name)).addClass("btn-primary");
	},
	async after_save(frm) {
		if (frm.doc.docstatus !== 0 || !frm.doc.supplier) return;
		const r = await frappe.db.get_value("Supplier", frm.doc.supplier, "hk_min_order_amount");
		const min = flt(r.message && r.message.hk_min_order_amount);
		const total = flt(frm.doc.base_net_total);
		if (!min || total >= min) return;
		const cur = frappe.defaults.get_default("currency");
		frappe.show_alert({
			message: __("Below {0}'s minimum order of {1} ({2} more needed). You can keep the draft, but it can't be submitted yet.",
				[frm.doc.supplier, format_currency(min, cur), format_currency(min - total, cur)]),
			indicator: "orange",
		}, 10);
	},
});

// Figma "Minimum-order warning": a standing banner on a draft below the supplier minimum.
// Display only; the server rule (purchasing.py) is what blocks submit.
async function hk_po_min_banner(frm) {
	if (frm.doc.docstatus !== 0 || frm.is_new() || !frm.doc.supplier) return;
	const r = await frappe.db.get_value("Supplier", frm.doc.supplier, "hk_min_order_amount");
	const min = flt(r.message && r.message.hk_min_order_amount);
	const total = flt(frm.doc.base_net_total);
	if (!min || total >= min) return;
	const cur = frappe.defaults.get_default("currency");
	frm.dashboard.add_section(`<div style="background:#f8efdc;border-radius:10px;padding:14px 18px;color:#203047">
		<div style="font-size:11px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:#745019">${__("Check")}</div>
		<div style="font-size:18px;font-weight:600;margin:4px 0">${__("Order is {0} below the supplier minimum", [format_currency(min - total, cur)])}</div>
		<div>${__("Current order value: {0} · Supplier minimum: {1}. Adjust item quantities before submitting.", [format_currency(total, cur), format_currency(min, cur)])}</div></div>`, __("Minimum order"));
}
