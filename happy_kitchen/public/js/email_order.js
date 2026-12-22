// Email Order: the email and its PDFs next to what the system read, plus ways to close a review.
const HK_EO = "happy_kitchen.hk_operations.gmail_orders.";

// Text read from mail can already hold "&amp;": show it as "&", then escape once.
function hk_eo_esc(s) {
	const t = s == null ? "" : String(s).replace(/&amp;/g, "&");
	return frappe.utils.escape_html(t);
}

const HK_EO_CSS = `<style>
.hk-eo { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; color: #203047; }
.hk-eo-left, .hk-eo-right { min-width: 0; }
.hk-eo-card { background: #fff; border: 1px solid #e5e6e8; border-radius: 14px; padding: 20px 24px; margin-bottom: 16px; }
.hk-eo-card h4 { font-size: 20px; font-weight: 600; margin: 0 0 4px; color: #203047; }
.hk-eo-card .sub { color: #657080; font-size: 14px; margin-bottom: 12px; }
.hk-eo-key { display: flex; gap: 16px; margin: 8px 0 12px; }
.hk-eo-key > div { flex: 1; min-width: 0; }
.hk-eo-key small { display: block; font-size: 11px; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; color: #657080; }
.hk-eo-key b { font-size: 18px; font-weight: 600; }
.hk-eo-left iframe { width: 100%; height: 70vh; border: 1px solid #e5e6e8; border-radius: 8px; margin-top: 4px; background: #fff; }
.hk-eo-line { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 12px 0; border-top: 1px solid #e5e6e8; }
.hk-eo-line .what { flex: 1 1 220px; min-width: 0; overflow-wrap: anywhere; }
.hk-eo-line .what b { font-size: 16px; font-weight: 600; }
.hk-eo-line .what .sub { margin: 2px 0 0; font-size: 14px; }
.hk-eo-pill { display: inline-flex; border-radius: 6px; padding: 5px 8px; font-size: 12px; font-weight: 600; background: #f6f5f2; color: #657080; white-space: nowrap; }
.hk-eo-pill.ok { background: #e7f1ea; color: #295c45; }
.hk-eo-pill.check { background: #f8efdc; color: #745019; }
.hk-eo-btn { min-height: 36px; padding: 6px 14px; border: 1px solid #e5e6e8; border-radius: 8px; background: #fff; color: #203047; font-size: 13px; font-weight: 600; cursor: pointer; }
.hk-eo-btn:hover { background: #f8ece6; }
.hk-eo-btn:disabled { opacity: .5; cursor: default; }
.hk-eo-btn.primary { background: #a43422; border-color: #a43422; color: #fff; }
.hk-eo-btn.primary:hover { background: #8a2818; }
.hk-eo-btn.change { border-style: dashed; }
.hk-eo-price { font-size: 12px; margin-top: 2px; }
.hk-eo-price-warn { color: #a43422; font-weight: 600; }
.hk-eo-po-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
.hk-eo-why { color: #657080; font-size: 14px; margin: 0 0 8px; padding-left: 18px; }
@media (min-width: 1000px) {
	.hk-eo { grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); align-items: start; }
	.hk-eo-left { position: sticky; top: 70px; align-self: start; }
	.hk-eo-left iframe { height: calc(100vh - 330px); }
}
</style>`;

// The customer's PO price next to ours (gmail_orders.apply_po_prices / order_prices.py).
function hk_eo_money(v) {
	return format_currency(v || 0, frappe.defaults.get_default("currency"), 2);
}

function hk_eo_price(l) {
	const po = flt(l.po_rate), ours = flt(l.our_rate);
	if (l.price_check === "Price differs")
		return `<div class="hk-eo-price hk-eo-price-warn">&#9888; ${__("PO price {0}, our price {1}", [hk_eo_money(po), hk_eo_money(ours)])}</div>`;
	if (l.price_check === "PO price used")
		return `<div class="hk-eo-price hk-eo-price-warn">${__("No price of ours: PO price {0} used", [hk_eo_money(po)])}</div>`;
	if (l.price_check === "No price")
		return `<div class="hk-eo-price hk-eo-price-warn">${__("No price on the PO or ours")}</div>`;
	if (l.price_check === "Same price")
		return `<div class="hk-eo-price text-muted">${__("PO price {0} (same as ours)", [hk_eo_money(po)])}</div>`;
	return "";
}

function hk_eo_render(frm, d) {
	frm._hk_review = d;
	const pre = (t) => `<pre style="white-space:pre-wrap;max-height:240px;overflow:auto;font-size:12px">${hk_eo_esc(t)}</pre>`;
	const files = d.files.map((f) => {
		const pdf = (f.file_name || "").toLowerCase().endsWith(".pdf");
		const link = `<a href="${hk_eo_esc(f.file_url)}" target="_blank">${hk_eo_esc(f.file_name)}</a>`;
		return pdf ? `<div style="margin-bottom:8px">${link}<iframe src="${hk_eo_esc(f.file_url)}"></iframe></div>` : `<div>${link}</div>`;
	}).join("");
	const left = `<div class="hk-eo-card"><h4>${__("What was sent")}</h4><div class="hk-eo-key"><div><small>${__("Customer")}</small><b>${hk_eo_esc(d.customer || "-")}</b></div></div>${files || ""}
		<details${files ? "" : " open"}><summary class="text-muted small">${__("Email text")}</summary>${pre(d.email_text || __("(empty)"))}</details>
		${d.pdf_text ? `<details><summary class="text-muted small">${__("What the reader got from the PDFs")}</summary>${pre(d.pdf_text)}</details>` : ""}</div>`;

	const canEdit = frappe.user.has_role("Sales Manager") || frappe.user.has_role("System Manager");
	const groups = [];
	d.lines.forEach((l) => {
		let g = groups.find((x) => x.po === (l.po_no || ""));
		if (!g) groups.push((g = { po: l.po_no || "", lines: [] }));
		g.lines.push(l);
	});
	const total = d.lines.filter((l) => l.item).length;
	const done = d.lines.filter((l) => l.item && l.item_confirmed).length;
	const pages = groups.map((g) => {
		const open = g.lines.filter((l) => l.item && !l.item_confirmed).length;
		const sos = [...new Set(g.lines.map((l) => l.sales_order).filter(Boolean))].join(", ");
		const dates = [...new Set(g.lines.map((l) => l.delivery_date).filter(Boolean))].map((x) => frappe.datetime.str_to_user(x)).join(", ");
		const rows = g.lines.map((l) => {
			const state = !l.item ? [__("No product"), "check"] : l.item_confirmed ? [__("Confirmed"), "ok"] : l.item_created ? [__("New product made"), "check"] : [__("Matched"), "ok"];
			const price = hk_eo_price(l);
			const confirm = canEdit && l.item && !l.item_confirmed ? `<button class="hk-eo-btn hk-eo-confirm" data-idx="${l.idx}">${__("Confirm item")}</button>` : "";
			const change = canEdit && l.item ? `<button class="hk-eo-btn change hk-eo-change" data-idx="${l.idx}">${__("Change item")}</button>` : "";
			return `<div class="hk-eo-line">
				<div class="what"><b>${hk_eo_esc(l.external_sku)} &rarr; ${hk_eo_esc(l.item_name || l.item || __("No product"))}</b>
					<div class="sub">${hk_eo_esc(l.description)} &middot; ${hk_eo_esc(l.qty)}</div>${price}</div>
				<span class="hk-eo-pill ${state[1]}">${hk_eo_esc(state[0])}</span>${confirm}${change}</div>`;
		}).join("");
		const title = g.po ? __("PO {0}", [g.po]) : __("Lines without a PO number");
		const btn = canEdit && open ? `<button class="hk-eo-btn primary hk-eo-po" data-po="${hk_eo_esc(g.po)}">${__("Confirm PO items")}</button>` : (open ? "" : `<span class="hk-eo-pill ok">&#10003; ${__("PO confirmed")}</span>`);
		return `<div class="hk-eo-card">
			<h4>${hk_eo_esc(title)}</h4><div class="sub">${dates ? hk_eo_esc(dates) : ""} ${sos ? "&middot; " + hk_eo_esc(sos) : ""}</div>
			${rows}<div class="hk-eo-po-head"><span></span>${btn}</div></div>`;
	}).join("");
	const unread = d.unparsed.length ? `<div class="text-danger small">${__("Lines it could not read")}</div>${pre(d.unparsed.join("\n"))}` : "";
	const err = d.error ? `<div class="text-danger small">${__("Error")}</div>${pre(d.error)}` : "";
	const why = d.reasons.map((r) => `<li>${hk_eo_esc(r)}</li>`).join("");
	const progress = total ? `<div class="sub"><b>${__("{0} of {1} lines confirmed", [done, total])}</b></div>` : "";
	const right = `<div class="hk-eo-card"><h4>${__("Review PO items")}</h4>${progress}<ul class="hk-eo-why">${why}</ul></div>
		${pages || `<p class="text-muted">${__("No order lines were read.")}</p>`}${unread}${err}`;
	frm.get_field("review_html").$wrapper.html(
		`${HK_EO_CSS}<div class="hk-eo"><div class="hk-eo-left">${left}</div><div class="hk-eo-right">${right}</div></div>`);

	const w = frm.get_field("review_html").$wrapper;
	w.find(".hk-eo-po").on("click", async (e) => {
		await frappe.xcall(HK_EO + "confirm_po", { name: frm.doc.name, po_no: $(e.currentTarget).data("po") || "" });
		frm.reload_doc();
	});
	w.find(".hk-eo-confirm").on("click", async (e) => {
		$(e.currentTarget).prop("disabled", true); // one write at a time; the form reloads from the saved record
		await frappe.xcall(HK_EO + "confirm_line_item", { name: frm.doc.name, idx: $(e.currentTarget).data("idx") });
		frm.reload_doc();
	});
	w.find(".hk-eo-change").on("click", (e) => {
		const idx = $(e.currentTarget).data("idx");
		frappe.prompt([{ fieldname: "item", fieldtype: "Link", options: "Item", label: __("Item"), reqd: 1 }],
			async (v) => {
				await frappe.xcall(HK_EO + "confirm_line_item", { name: frm.doc.name, idx, item: v.item });
				frm.reload_doc();
			}, __("Change item"), __("Change item"));
	});
}

// Full-screen "Enter order": the PDF big on the left, the order fields on the right.
async function hk_eo_enter(frm) {
	const d = await frappe.xcall(HK_EO + "manual_order_data", { name: frm.doc.name });
	if (d.locked) return frappe.msgprint(__("The sales order {0} is already submitted. Change it on the order itself.", [d.sales_order]));
	const files = ((frm._hk_review && frm._hk_review.files) || []).filter((f) => (f.file_name || "").toLowerCase().endsWith(".pdf"));
	const tabs = files.map((f, i) => `<button class="btn btn-xs btn-default hk-en-tab" data-i="${i}">${hk_eo_esc(f.file_name)}</button>`).join(" ");
	const text = (frm._hk_review && frm._hk_review.email_text) || "";
	const $o = $(`<div class="hk-en" style="position:fixed;inset:0;z-index:1050;background:var(--bg-color);display:flex;flex-direction:column">
		<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 16px;background:var(--control-bg)">
			<b>${hk_eo_esc(frm.doc.subject || frm.doc.name)}</b><span><button class="btn btn-sm btn-default hk-en-close">${__("Close")}</button></span></div>
		<div style="flex:1;display:grid;grid-template-columns:3fr 2fr;gap:12px;padding:12px;min-height:0">
			<div style="display:flex;flex-direction:column;min-height:0"><div style="margin-bottom:6px">${tabs}</div>
				${files.length ? '<iframe class="hk-en-pdf" style="flex:1;width:100%;border:1px solid var(--border-color);background:#fff"></iframe>' : `<pre style="white-space:pre-wrap;overflow:auto">${hk_eo_esc(text)}</pre>`}</div>
			<div style="overflow:auto"><div class="hk-en-form"></div>
				<table class="table table-sm"><thead><tr><th>${__("Item")}</th><th style="width:90px">${__("Qty")}</th><th style="width:100px">${__("Rate")}</th><th style="width:30px"></th></tr></thead><tbody class="hk-en-rows"></tbody></table>
				<button class="btn btn-xs btn-default hk-en-add">+ ${__("Add line")}</button>
				<div style="margin-top:16px"><button class="btn btn-primary hk-en-save">${__("Save draft order")}</button></div></div></div></div>`).appendTo("body");
	const show = (i) => $o.find(".hk-en-pdf").attr("src", files[i].file_url);
	if (files.length) show(0);
	$o.find(".hk-en-tab").on("click", (e) => show($(e.currentTarget).data("i")));
	const mk = (parent, df, value) => { const c = frappe.ui.form.make_control({ parent, df, render_input: true }); c.set_value(value || ""); return c; };
	const f = $o.find(".hk-en-form")[0];
	const customer = mk(f, { fieldtype: "Link", options: "Customer", label: __("Customer"), fieldname: "c" }, d.customer);
	const po = mk(f, { fieldtype: "Data", label: __("PO number"), fieldname: "p" }, d.po_no);
	const dd = mk(f, { fieldtype: "Date", label: __("Delivery date"), fieldname: "d" }, d.delivery_date);
	const rows = [];
	const add = (r) => {
		const $tr = $(`<tr><td><div class="i"></div>${r.hint ? `<div class="small text-muted">${hk_eo_esc(r.hint)}</div>` : ""}</td><td><div class="q"></div></td><td><div class="r"></div></td><td><a class="x">&times;</a></td></tr>`).appendTo($o.find(".hk-en-rows"));
		const row = { item: mk($tr.find(".i")[0], { fieldtype: "Link", options: "Item", fieldname: "i" }, r.item),
			qty: mk($tr.find(".q")[0], { fieldtype: "Float", fieldname: "q" }, r.qty || ""),
			rate: mk($tr.find(".r")[0], { fieldtype: "Currency", fieldname: "r" }, r.rate || "") };
		$tr.find(".x").on("click", () => { rows.splice(rows.indexOf(row), 1); $tr.remove(); });
		rows.push(row);
	};
	(d.rows.length ? d.rows : [{}, {}, {}]).forEach(add);
	$o.find(".hk-en-add").on("click", () => add({}));
	$o.find(".hk-en-close").on("click", () => $o.remove());
	$o.find(".hk-en-save").on("click", async () => {
		const res = await frappe.xcall(HK_EO + "save_manual_order", { name: frm.doc.name, customer: customer.get_value(), po_no: po.get_value(), delivery_date: dd.get_value(),
			rows: JSON.stringify(rows.map((r) => ({ item: r.item.get_value(), qty: r.qty.get_value(), rate: r.rate.get_value() }))) });
		$o.remove();
		frappe.show_alert({ message: __("Draft order {0} saved", [res.sales_order]), indicator: "green" });
		frm.reload_doc();
	});
}

frappe.ui.form.on("Email Order", {
	async refresh(frm) {
		if (frm.is_new()) return;
		if (frm.page && frm.page.sidebar && !frm.__hk_side_hidden) { frm.__hk_side_hidden = true; frm.page.sidebar.hide(); }
		try {
			hk_eo_render(frm, await frappe.xcall(HK_EO + "review_data", { name: frm.doc.name }));
		} catch (e) {
			frm.get_field("review_html").$wrapper.html(`<div class="text-danger">${__("The review could not be shown.")} ${hk_eo_esc(e && (e.message || e))}</div>`);
		}
		if (!["Needs review", "Failed", "Draft order", "Revised"].includes(frm.doc.status)) return;
		const confirmOrder = () => {
			frm.add_custom_button(__("Order confirmed"), () => {
				const d = frm._hk_review || { lines: [] };
				const open = d.lines.filter((l) => l.item && !l.item_confirmed).length;
				let msg = open
					? __("{0} lines are not confirmed yet. Confirm the whole order anyway? This confirms the items and submits the draft sales order.", [open])
					: __("The order matches the PDF? This confirms the items and submits the draft sales order.");
				if (d.price_differs)
					msg = __("{0} lines have a PO price that is not our price (our price is on the order).", [d.price_differs]) + "<br><br>" + msg;
				frappe.confirm(msg, async () => {
					await frappe.xcall(HK_EO + "confirm_order", { name: frm.doc.name });
					frm.reload_doc();
				});
			}).addClass("btn-primary");
		};
		if (!["Needs review", "Failed"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Enter order"), () => hk_eo_enter(frm));
			return confirmOrder();
		}
		if (!frm.doc.sales_order) {
			frm.add_custom_button(__("Read again"), async () => {
				const status = await frappe.xcall(HK_EO + "reprocess", { name: frm.doc.name });
				frappe.show_alert({ message: __("Status: {0}", [__(status)]), indicator: "green" });
				frm.reload_doc();
			});
		}
		frm.add_custom_button(__("Enter order"), () => hk_eo_enter(frm)).addClass("btn-primary");
		frm.add_custom_button(__("Mark as entered by hand"), () => {
			frappe.prompt(
				[{ fieldname: "sales_order", fieldtype: "Link", options: "Sales Order", label: __("Sales Order you made (optional)") }],
				async (v) => {
					await frappe.xcall(HK_EO + "mark_done_by_hand", { name: frm.doc.name, sales_order: v.sales_order || null });
					frm.reload_doc();
				}, __("Entered by hand"), __("Done"));
		});
		frm.add_custom_button(__("Not an order"), () => {
			frappe.confirm(__("Close this email as not an order?"), async () => {
				await frappe.xcall(HK_EO + "mark_not_order", { name: frm.doc.name });
				frm.reload_doc();
			});
		});
		confirmOrder();
	},
});
