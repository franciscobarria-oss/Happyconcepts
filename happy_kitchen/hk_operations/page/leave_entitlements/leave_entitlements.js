// Copyright (c) 2026, Happy Kitchen and contributors
// Leave Entitlements: one row per employee with what they actually have now (annual leave, statutory
// holidays, sick leave, other leave types). The pencil edits a figure (a reason is asked for).
(() => {
const API = "happy_kitchen.hk_operations.leave_overview_api.";
const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
const num = (v) => (v == null || v === "" ? "" : Number(v).toString());

function css() {
	if (document.getElementById("hkle-css")) return;
	$(`<style id="hkle-css">
	.hkle table { width: 100%; border-collapse: collapse; background: var(--card-bg); }
	.hkle th, .hkle td { padding: 8px 10px; border-bottom: 1px solid var(--border-color); text-align: left; white-space: nowrap; }
	.hkle th { font-size: 12px; color: var(--text-muted); text-transform: uppercase; }
	.hkle td.n { text-align: right; font-variant-numeric: tabular-nums; }
	.hkle .sub { color: var(--text-muted); font-size: 12px; }
	.hkle .edit { cursor: pointer; margin-left: 6px; color: var(--text-muted); }
	.hkle .wrap { overflow-x: auto; }
	</style>`).appendTo("head");
}

frappe.pages["leave-entitlements"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Leave Entitlements"), single_column: true });
	css();
	wrapper.hkle = new LeaveEntitlements(page);
};
frappe.pages["leave-entitlements"].on_page_show = (wrapper) => wrapper.hkle.load();

class LeaveEntitlements {
	constructor(page) {
		this.page = page;
		this.which = "Full-time";
		this.filter = page.add_select(__("Show"), []);
		this.filter.on("change", () => { this.which = this.filter.val(); this.load(); });
		page.set_secondary_action(__("Refresh"), () => this.load());
		this.body = $('<div class="hkle"></div>').appendTo(page.main);
	}

	load() {
		frappe.call({ method: API + "rows", args: { which: this.which }, freeze: false }).then((r) => {
			this.data = r.message;
			if (!this.filter.children().length) {
				this.filter.empty();
				this.data.filters.forEach((f) => this.filter.append(`<option value="${esc(f)}">${esc(__(f))}</option>`));
			}
			this.filter.val(this.which);
			this.render();
		});
	}

	cell(emp, kind, value, label) {
		const edit = `<span class="edit" data-emp="${esc(emp)}" data-kind="${esc(kind)}" data-value="${esc(value)}" title="${__("Edit")}">✎</span>`;
		return `<td class="n">${esc(num(value))}${edit}</td>`;
	}

	render() {
		const d = this.data;
		const others = d.other_types;
		const head = [__("Staff"), __("Type"), __("Start"), __("Original start"), __("AL balance"), __("AL this year"),
			__("SH entitled"), __("SH taken"), __("SH left"), __("SL balance")].concat(others.map((t) => __(t)));
		const rows = d.rows.map((r) => {
			const extra = others.map((t) => r.other[t] ? this.cell(r.employee, t, r.other[t].balance) : "<td></td>").join("");
			return `<tr><td><b>${esc(r.name)}</b><div class="sub">${esc(r.employee)}${r.status !== "Active" ? " · " + esc(r.status) : ""}</div></td>
				<td>${esc(r.employment_type)}</td><td>${esc(r.start)}</td><td>${esc(r.original_start)}</td>
				${this.cell(r.employee, "Annual Leave", r.al.balance)}
				<td class="n">${esc(num(r.al.allocated))}<div class="sub">${esc(r.al.to)}</div></td>
				<td class="n">${esc(r.sh.entitled)}</td>
				${this.cell(r.employee, "Statutory holidays taken", r.sh.taken)}
				<td class="n">${esc(num(r.sh.balance))}</td>
				${this.cell(r.employee, "Sick Leave", r.sl.balance)}${extra}</tr>`;
		}).join("");
		this.body.html(`<p class="sub">${__("Leave year")} ${esc(d.year[0])} – ${esc(d.year[1])}. ${__("SH taken is assumed to be every holiday that has passed until you type a figure.")}</p>
			<div class="wrap"><table><thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>
			<tbody>${rows || `<tr><td colspan="${head.length}">${__("Nobody in this list.")}</td></tr>`}</tbody></table></div>`);
		this.body.find(".edit").on("click", (e) => this.edit($(e.currentTarget)));
	}

	edit($el) {
		const emp = $el.data("emp"), kind = $el.data("kind");
		frappe.prompt([
			{ fieldname: "days", label: __("{0}: days", [__(kind)]), fieldtype: "Float", reqd: 1, default: Number($el.data("value")) },
			{ fieldname: "reason", label: __("Why is it changed?"), fieldtype: "Small Text", reqd: 1 },
		], (v) => {
			frappe.call({ method: API + "set_entitlement", args: { employee: emp, kind, days: v.days, reason: v.reason } })
				.then(() => { frappe.show_alert({ message: __("Saved"), indicator: "green" }); this.load(); });
		}, __("Change {0} for {1}", [__(kind), emp]), __("Save"));
	}
}
})();
