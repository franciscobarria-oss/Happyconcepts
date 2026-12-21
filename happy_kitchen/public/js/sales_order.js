// Product labels for a submitted order: a summary line, "Print labels" and the label queue.
frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		hk_hide_side_panel(frm);
		hk_order_stage(frm);
		hk_revision_buttons(frm);
		hk_price_warnings(frm);
		if (frm.doc.docstatus !== 1) return;
		frappe.call("happy_kitchen.hk_operations.labels.sales_order_labels", { sales_order: frm.doc.name }).then(({ message: jobs }) => {
			jobs = jobs || [];
			frm.add_custom_button(__("Print labels"), () => hk_print_labels_dialog(frm, jobs), __("Labels"));
			frm.add_custom_button(__("Label queue"), () => frappe.set_route("List", "Label Job", { sales_order: frm.doc.name }), __("Labels"));
			if (!jobs.length) return;
			const count = (s) => jobs.filter((j) => j.status === s).reduce((n, j) => n + (j.label_count || 0), 0);
			const parts = [
				[count("Printed"), __("printed"), "green"],
				[count("Queued") + count("Printing"), __("waiting for the printer"), "blue"],
				[count("Needs check"), __("waiting for a label check"), "orange"],
				[count("Failed"), __("failed"), "red"],
			].filter(([n]) => n);
			if (parts.length)
				frm.dashboard.add_comment(
					`<b>${__("Labels")}:</b> ` + parts.map(([n, t, c]) => `<span class="indicator-pill ${c}">${n} ${t}</span>`).join(" "),
					"blue", true
				);
		});
	},
});

function hk_print_labels_dialog(frm, jobs) {
	const done = {};
	jobs.filter((j) => j.status === "Printed").forEach((j) => (done[j.so_detail] = (done[j.so_detail] || 0) + j.qty));
	const d = new frappe.ui.Dialog({
		title: __("Print labels for {0}", [frm.doc.name]),
		size: "large",
		fields: [
			{
				fieldtype: "HTML",
				options: `<p class="text-muted">${__("Pick the lines to print. Pieces = how many pieces the labels cover; the item's Pieces per label decides how many labels that is.")}</p>`,
			},
			{
				fieldname: "rows", fieldtype: "Table", cannot_add_rows: true, in_place_edit: true,
				data: frm.doc.items.map((it) => ({
					so_detail: it.name, item_code: it.item_code, item_name: it.item_name,
					qty: it.stock_qty || it.qty, printed: done[it.name] || 0, print: done[it.name] ? 0 : 1,
				})),
				fields: [
					{ fieldname: "print", fieldtype: "Check", label: __("Print"), in_list_view: 1, columns: 1 },
					{ fieldname: "item_name", fieldtype: "Data", label: __("Product"), in_list_view: 1, read_only: 1, columns: 5 },
					{ fieldname: "qty", fieldtype: "Float", label: __("Pieces"), in_list_view: 1, columns: 2 },
					{ fieldname: "printed", fieldtype: "Float", label: __("Already printed"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "so_detail", fieldtype: "Data", hidden: 1 },
					{ fieldname: "item_code", fieldtype: "Data", hidden: 1 },
				],
			},
		],
		primary_action_label: __("Send to printer"),
		primary_action(v) {
			const rows = (v.rows || []).filter((r) => r.print && r.qty > 0).map((r) => ({ so_detail: r.so_detail, qty: r.qty }));
			if (!rows.length) return frappe.msgprint(__("Tick at least one line."));
			frappe.call({
				method: "happy_kitchen.hk_operations.labels.queue_sales_order",
				args: { sales_order: frm.doc.name, rows },
				freeze: true,
			}).then(({ message }) => {
				d.hide();
				frappe.show_alert({ message: __("{0} label job(s) added.", [(message || []).length]), indicator: "green" });
				frm.reload_doc();
			});
		},
	});
	d.show();
}

// Revised orders: handoff banner, before / after card and "Mark revision as checked" (managers).
// "Revision checked" is not a workflow status: the banner follows the saved hk_needs_review flag and
// the history stays. Nothing here blocks delivery; that rule is enforced where it already was.
function hk_revision_buttons(frm) {
	if (frm.is_new() || !(frm.doc.hk_revision_count || frm.doc.hk_needs_review)) return;
	frm.add_custom_button(__("Revision history"), () => frappe.set_route("List", "Order Revision", { sales_order: frm.doc.name }), __("Revision"));
	const manager = frappe.user.has_role("Sales Manager") || frappe.user.has_role("System Manager");
	const mark = async (btn) => {
		if (btn) btn.disabled = true; // one write at a time
		await frappe.xcall("happy_kitchen.hk_operations.revisions_api.mark_checked", { sales_order: frm.doc.name });
		frm.reload_doc();
	};
	if (frm.doc.hk_needs_review && manager)
		frm.add_custom_button(__("Mark revision as checked"), () => mark(), __("Revision")).addClass("btn-primary");
	frappe.xcall("happy_kitchen.hk_operations.revisions_api.latest_revision", { sales_order: frm.doc.name }).then((rev) => {
		const esc = frappe.utils.escape_html;
		const money = (v) => format_currency(v, frm.doc.currency, 2);
		const qty = (v) => `${flt(v)} ${__("pcs")}`;
		const flagged = !!frm.doc.hk_needs_review;
		const banner = `<div class="hk-so-banner"><small>${__("Order handoff")}</small>
			<b>${flagged ? __("Revised: check before delivering") : __("Revision checked")}</b>
			<div>${rev ? esc(rev.summary) : __("This order was changed after it came in. Check the changes before delivering.")}</div></div>`;
		let card = "";
		if (rev) {
			const rows = rev.rows.map((r) => `<div class="hk-so-row"><span class="hk-so-item">${esc(r.item_name)}</span>
				<span>${qty(r.before)}</span><span${flt(r.before) !== flt(r.after) ? ' class="hk-so-changed"' : ""}>${qty(r.after)}</span>
				<span>${r.rate == null ? "" : money(r.rate)}</span></div>`).join("");
			card = `<div class="hk-so-card"><h4>${__("Revision history")}</h4>
				<div class="hk-so-sub">${esc(frappe.datetime.str_to_user(rev.revised_on.slice(0, 10)))} ${esc(rev.revised_on.slice(11, 16))} &middot; ${esc(__(rev.source === "Email" ? "Customer email" : "Staff"))}${rev.applied ? "" : " &middot; " + esc(__("Proposed, not applied to the order"))}</div>
				<div class="hk-so-row hk-so-head"><span class="hk-so-item">${__("Item")}</span><span>${__("Before")}</span><span>${__("After")}</span><span>${__("Unit price")}</span></div>
				${rows}<div class="hk-so-total"><small>${flagged ? __("Revised total") : __("Order total")}</small><b>${money(frm.doc.grand_total)}</b></div>
				${flagged && manager ? `<button class="hk-so-btn primary hk-so-mark">${__("Mark revision as checked")}</button>` : ""}</div>`;
		}
		frm.dashboard.add_section(`<div class="hk-so">${banner}${card}</div>`, "");
		frm.dashboard.wrapper.find(".hk-so-mark").on("click", (e) => mark(e.currentTarget));
	}).catch(() => {
		// permission or network: keep the plain flag so the warning is never lost
		if (frm.doc.hk_needs_review)
			frm.dashboard.add_comment(__("This order was changed after it came in. Check the changes before delivering."), "orange", true);
	});
}

// Draft -> Confirmed -> Completed: a step bar on top and one button for the next step.
// Same rules as hk_operations/order_stage.py (built on docstatus / status / per_delivered only).
function hk_so_stage(doc) {
	const delivered = flt(doc.per_delivered);
	if (doc.docstatus === 0) return { stage: "Draft", color: "gray", next: "confirm" };
	if (doc.docstatus === 2) return { stage: "Cancelled", color: "red" };
	if (delivered >= 100 || doc.status === "Completed" || doc.status === "Closed")
		return { stage: "Completed", color: "green", invoiced: flt(doc.per_billed) >= 100, no_dn: delivered < 100 };
	if (doc.status === "On Hold") return { stage: "On Hold", color: "orange" };
	const late = !!doc.delivery_date && doc.delivery_date < frappe.datetime.get_today();
	return { stage: "Confirmed", color: late ? "red" : "blue", late, part: delivered > 0, next: "deliver" };
}

function hk_order_stage(frm) {
	if (frm.is_new()) return;
	const s = hk_so_stage(frm.doc);
	const steps = ["Draft", "Confirmed", "Completed"];
	const at = steps.indexOf(s.stage);
	const bar = steps.map((name, i) => `<span class="hk-so-step${i === at ? " now" : ""}${at >= 0 && i < at ? " done" : ""}" aria-current="${i === at ? "step" : "false"}">${__(name)}</span>`).join("");
	const notes = [];
	if (at < 0) notes.push(`<b>${__(s.stage)}</b>`);
	if (s.late) notes.push(`<span class="text-danger">${__("Late: the delivery date has passed.")}</span>`);
	if (s.part) notes.push(__("{0}% delivered so far.", [Math.round(flt(frm.doc.per_delivered))]));
	if (s.no_dn) notes.push(__("Completed without a delivery note."));
	if (s.stage === "Completed" && !s.invoiced) notes.push(__("Not invoiced yet."));
	frm.dashboard.add_section(`<div class="hk-so"><div class="hk-so-card"><h4>${__("Order progress")}</h4><div class="hk-so-steps">${bar}</div>${notes.length ? `<div class="hk-so-sub">${notes.join(" ")}</div>` : ""}</div></div>`, "");

	// The one main button in the top bar: Confirm on a draft, Complete on a confirmed order.
	if (frm.is_dirty()) return;
	if (s.next === "confirm" && frm.has_perm("submit")) {
		if (frm.doc.hk_email_order)
			frm.page.set_primary_action(__("Confirm and next"), () => hk_confirm_and_next(frm), "check");
		else frm.page.set_primary_action(__("Confirm"), () => frm.savesubmit(), "check");
	}
	if (s.next === "deliver" && frappe.model.can_create("Delivery Note"))
		frm.page.set_primary_action(__("Complete"), () => hk_mark_delivered(frm), "check");
}

// Confirm this draft from an email, then open the next draft from email that still needs checking
// (oldest delivery date first). Nothing is left to do when there is none.
function hk_confirm_and_next(frm) {
	const name = frm.doc.name;
	frm.savesubmit(null, () => {
		frappe.call({
			method: "frappe.client.get_list",
			args: {
				doctype: "Sales Order",
				filters: { docstatus: 0, hk_email_order: ["is", "set"], name: ["!=", name] },
				fields: ["name"],
				order_by: "delivery_date asc, creation asc",
				limit_page_length: 1,
			},
		}).then(({ message }) => {
			const next = message && message[0];
			if (next) frappe.set_route("Form", "Sales Order", next.name);
			else frappe.show_alert({ message: __("Confirmed. No more draft orders from email to check."), indicator: "green" });
		});
	});
}

function hk_mark_delivered(frm) {
	if (frm.doc.hk_needs_review)
		return frappe.msgprint(__("This order was revised. Mark the revision as checked before delivering."));
	frappe.confirm(
		__("Complete {0}? This marks everything not yet delivered as delivered.", [frm.doc.name]),
		() => frappe.call({
			method: "happy_kitchen.hk_operations.order_stage_api.mark_delivered",
			args: { sales_order: frm.doc.name },
			freeze: true,
			freeze_message: __("Completing the order..."),
		}).then(({ message }) => {
			const dn = message && message.delivery_note;
			frappe.show_alert({
				message: dn ? __("Completed: delivered with {0}", [dn]) : __("Order completed."),
				indicator: "green",
			});
			frm.reload_doc();
		})
	);
}

// Price warnings (never blocking): lines whose rate is not the customer's PO price, and draft lines
// with no price at all. Same rule as hk_operations/order_prices.differs (half a cent tolerance).
function hk_price_warnings(frm) {
	if (frm.is_new() || frm.doc.docstatus === 2) return;
	const money = (v) => format_currency(v, frm.doc.currency, 2);
	const name = (r) => frappe.utils.escape_html(r.item_name || r.item_code || "");
	const differs = (frm.doc.items || []).filter((r) => flt(r.hk_po_rate) > 0 && flt(r.rate) > 0 && Math.abs(flt(r.hk_po_rate) - flt(r.rate)) >= 0.005);
	if (differs.length) {
		const rows = differs.map((r) => __("{0}: PO {1}, order {2}", [name(r), money(r.hk_po_rate), money(r.rate)])).join("; ");
		frm.dashboard.add_comment(`<b>${__("Price differs from the customer's PO")}:</b> ${rows}`, "orange", true);
	}
	if (frm.doc.docstatus !== 0) return;
	const missing = (frm.doc.items || []).filter((r) => r.item_code && !flt(r.rate));
	if (missing.length)
		frm.dashboard.add_comment(`<b>${__("No price")}:</b> ${missing.map(name).join(", ")}`, "orange", true);
}


// The right-hand panel (Assign, Attachments, Tags, Share) is hidden when an order opens (Francisco,
// 2026-11-03). Once per form, so the standard "..." > Toggle Sidebar still brings it back.
function hk_hide_side_panel(frm) {
	if (frm.__hk_side_panel_hidden || !frm.page || !frm.page.sidebar) return;
	frm.__hk_side_panel_hidden = true;
	frm.page.sidebar.hide();
}
