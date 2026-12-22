// Delivery Note form (Figma "Delivery note"): source records card and an optional print button.
// Printing is only on demand: nothing here prints or opens a print view by itself.
frappe.ui.form.on("Delivery Note", {
	refresh(frm) {
		if (frm.is_new()) return;
		hk_dn_sources(frm);
		if (frm.doc.docstatus === 1) {
			const $b = frm.add_custom_button(__("Print delivery note"), () => {
				const url = frappe.urllib.get_full_url(
					"/printview?doctype=Delivery%20Note&name=" + encodeURIComponent(frm.doc.name) +
					"&format=" + encodeURIComponent("HK Delivery Note") + "&trigger_print=0"
				);
				window.open(url, "_blank");
			});
			$b.removeClass("btn-default").addClass("btn-primary");
		}
	},
});

function hk_dn_sources(frm) {
	const esc = frappe.utils.escape_html;
	const orders = [...new Set((frm.doc.items || []).map((r) => r.against_sales_order).filter(Boolean))];
	const rows = orders.map((so) => `<div style="padding:10px 0;border-bottom:1px solid #e5e6e8">
		<a href="/app/sales-order/${encodeURIComponent(so)}" style="font-weight:600;color:#203047">${__("Sales order {0}", [esc(so)])}</a></div>`);
	if (frm.doc.po_no) rows.push(`<div style="padding:10px 0"><b>${__("Customer PO {0}", [esc(frm.doc.po_no)])}</b>
		<div style="color:#657080">${__("Customer reference")}${frm.doc.po_date ? " · " + frappe.datetime.str_to_user(frm.doc.po_date) : ""}</div></div>`);
	if (!rows.length) return;
	frm.dashboard.add_section(`<div style="background:#fff;border:1px solid #e5e6e8;border-radius:14px;padding:16px 20px">
		<div style="font-size:18px;font-weight:600;color:#203047;margin-bottom:4px">${__("Source records")}</div>${rows.join("")}</div>`, __("Source records"));
}
