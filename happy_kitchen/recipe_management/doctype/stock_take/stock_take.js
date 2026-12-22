// Copyright (c) 2026, Happy Kitchen and contributors
// For license information, please see license.txt

const HK_STK = "happy_kitchen.recipe_management.doctype.stock_take.stock_take.";

frappe.ui.form.on("Stock Take", {
	refresh(frm) {
		// counts go through Submit for Approval / Approve, not ERPNext's own Submit
		frm.set_intro("");
		frm.disable_save();
		frm.page.clear_primary_action();
		const status = frm.doc.status;
		const is_approver = frappe.user.has_role("Stock Take Approver");
		const own = frm.doc.submitted_by === frappe.session.user;

		if (frm.doc.rejection_comment && status === "Draft") {
			frm.dashboard.set_headline_alert(
				`${__("Rejected by {0}", [frm.doc.rejected_by])}: ${frappe.utils.escape_html(frm.doc.rejection_comment)}`,
				"red"
			);
		}
		if (frm.is_new()) {
			frm.enable_save();
			return;
		}
		hk_stk_review(frm);
		frm.add_custom_button(__("Open Count Screen"), () => frappe.set_route("stock-take-count", frm.doc.name));
		frm.add_custom_button(__("Print Count Sheet"), () =>
			window.open(`/api/method/happy_kitchen.recipe_management.count_print.sheet?take=${encodeURIComponent(frm.doc.name)}`)
		);

		if (status === "Draft" && frm.doc.docstatus === 0) {
			frm.page.set_primary_action(__("Submit for Approval"), async () => {
				const missing = await frappe.xcall(HK_STK + "uncounted_items", { name: frm.doc.name });
				const esc = frappe.utils.escape_html;
				const warning = missing.length
					? `<p class="text-danger"><b>${esc(__("{0} items have no count and will be set to 0:", [missing.length]))}</b></p><ul>${
						missing.slice(0, 15).map((m) => `<li>${esc(m.item_name)}</li>`).join("")}${
						missing.length > 15 ? `<li>${esc(__("and {0} more", [missing.length - 15]))}</li>` : ""}</ul>`
					: "";
				frappe.confirm(warning + __("Submit this count for approval? It can't be changed while it waits."), () =>
					frm.call({ method: HK_STK + "submit_for_approval", args: { name: frm.doc.name, zero_missing: missing.length ? 1 : 0 }, freeze: true }).then(() => frm.reload_doc())
				);
			});
		}
		if (status === "Submitted" && frm.doc.docstatus === 0 && is_approver) {
			if (own) {
				frm.dashboard.set_headline_alert(__("You submitted this count, so another approver has to approve or reject it."), "orange");
			} else {
				frm.page.set_primary_action(__("Approve"), () =>
					frappe.confirm(__("Approve this count? It will be locked and used as stock for the variance report."), () =>
						frm.call({ method: HK_STK + "approve", args: { name: frm.doc.name }, freeze: true }).then(() => frm.reload_doc())
					)
				);
				frm.add_custom_button(__("Reject"), () =>
					frappe.prompt(
						{ fieldname: "comment", fieldtype: "Small Text", label: __("Why is it rejected?"), reqd: 1 },
						(v) => frm.call({ method: HK_STK + "reject", args: { name: frm.doc.name, comment: v.comment }, freeze: true }).then(() => frm.reload_doc()),
						__("Reject Count"),
						__("Reject")
					)
				);
			}
		}
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Inventory Variance"), () =>
				frappe.set_route("query-report", "Inventory Variance", { closing_stock_take: frm.doc.name })
			);
		}
	},
});

// Figma "Approver review": what was counted and what the submitter confirmed as zero.
// Read only; Approve / Reject stay the existing buttons and server checks.
function hk_stk_review(frm) {
	if (!["Submitted", "Approved"].includes(frm.doc.status)) return;
	const esc = frappe.utils.escape_html;
	const rows = (frm.doc.items || []).filter((r) => r.counted || r.auto_zero);
	if (!rows.length) return;
	const packs = (r) => [[r.counted_packs, r.pack_factor, r.pack_uom], [r.counted_packs_2, r.pack_factor_2, r.pack_uom_2], [r.counted_packs_3, r.pack_factor_3, r.pack_uom_3]]
		.filter(([n]) => flt(n)).map(([n, f, u]) => `${format_number(n, null, 0)} × ${format_number(f, null, 0)} ${esc(r.stock_uom || "")} ${esc(u || "")}`).join(" + ");
	const zero = rows.filter((r) => r.auto_zero);
	const th = '<th style="padding:8px 12px;font-size:11px;letter-spacing:.07em;text-transform:uppercase;color:#657080;text-align:left">';
	const body = rows.map((r) => `<tr style="border-bottom:1px solid #e5e6e8">
		<td style="padding:14px 12px"><b>${esc(r.item_name || r.item)}</b></td>
		<td style="padding:14px 12px">${r.auto_zero ? __("Blank on count sheet") : (packs(r) || "-")}</td>
		<td style="padding:14px 12px">${format_number(r.stock_qty || r.counted_qty || 0, null, 2)} ${esc(r.stock_uom || "")}</td>
		<td style="padding:14px 12px">${r.auto_zero ? __("Confirmed as zero") : __("Counted")}</td></tr>`).join("");
	const card = (inner) => `<div style="background:#fff;border:1px solid #e5e6e8;border-radius:14px;padding:18px 20px;margin-bottom:12px">${inner}</div>`;
	let html = card(`<div style="font-size:20px;font-weight:600;margin-bottom:8px">${__("Counts to review")}</div>
		<div style="color:#657080;margin-bottom:8px">${__("See what was entered and what was confirmed as zero.")}</div>
		<table style="width:100%;border-collapse:collapse"><thead style="background:#f6f5f2"><tr>${th}${__("Ingredient")}</th>${th}${__("Count details")}</th>${th}${__("Total")}</th>${th}${__("Count method")}</th></tr></thead><tbody>${body}</tbody></table>`);
	if (zero.length && frm.doc.status === "Submitted") {
		html += `<div style="background:#f8efdc;border-radius:10px;padding:14px 18px;margin-bottom:12px">
			<div style="font-size:11px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:#745019">${__("Check")}</div>
			<div style="font-size:18px;font-weight:600;margin:4px 0">${__("Review zero quantities before approving")}</div>
			<div>${__("{0} was left blank, then explicitly confirmed as zero by the submitter.", [zero.map((r) => esc(r.item_name || r.item)).join(", ")])}</div></div>`;
	}
	frm.dashboard.add_section(html, __("Counts to review"));
}
