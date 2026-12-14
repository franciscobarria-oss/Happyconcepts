// Monthly pay sheet (HR redesign, Figma frame 24). Reads the same server rows as the Monthly Pay Sheet
// report (pay_sheet_api.rows, HR Manager / System Manager only). Styles: public/css/hr_design.css (.hk-hr).
frappe.pages["hr-pay-sheet"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Monthly pay sheet"), single_column: true });
	const esc = (v) => frappe.utils.escape_html(String(v == null ? "" : v));
	const money = (v) => (Number(v) || 0).toLocaleString("en-HK", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
	const body = $('<div class="hk-hr"></div>').appendTo(page.main);
	const state = { month: frappe.datetime.add_months(frappe.datetime.get_today(), -1).slice(0, 7), rows: [], error: "" };
	const sum = (k) => state.rows.reduce((t, r) => t + (Number(r[k]) || 0), 0);

	function slipUrl(r) {
		return `/api/method/happy_kitchen.hk_operations.pay_sheet_api.slip?employee=${encodeURIComponent(r.employee)}&month=${state.month}`;
	}

	function rowHtml(r) {
		const fix = r.problems ? `<span class="hr-pill" style="background:#fdecea;color:#a43422">${esc(r.problems)}</span>` : esc(__("No issues"));
		return `<tr><td><a href="/desk/employee/${encodeURIComponent(r.employee)}">${esc(r.employee_name)}</a>` +
			`<div class="hr-muted">${esc(money(r.hours))} h</div></td>` +
			`<td>${esc(money(r.rate))}${r.type === "Hourly" ? " / h" : ""}<div class="hr-muted">${esc(money(r.basic))}</div></td>` +
			`<td>${esc(money(r.overtime))}<div class="hr-muted">${esc(money(r.total))}</div></td>` +
			`<td>${esc(money(r.mpf_employee))}<div class="hr-muted">${esc(money(r.net))}</div></td>` +
			`<td>${esc(r.bank_name || "")}<div class="hr-muted">${esc(r.bank_ac_no || "")} · ${fix}</div></td>` +
			`<td><a href="${slipUrl(r)}" target="_blank" rel="noopener">${esc(__("Download"))} →</a></td></tr>`;
	}

	function draw() {
		const stat = (label, v) => `<div class="hr-card" style="background:var(--hr-bg)"><span class="hr-muted">${esc(label)}</span>` +
			`<strong style="font-size:24px">HK$${esc(money(v))}</strong></div>`;
		const head = [__("Employee / hours"), __("Rate / Basic"), __("OT / Gross"), __("MPF / Net"), __("Bank / Fixes"), __("Slip")]
			.map((h) => `<th>${esc(h)}</th>`).join("");
		const empty = `<tr><td colspan="6" class="hr-muted">${esc(__("No pay rows for this month."))}</td></tr>`;
		body.html(
			`<div class="hr-head"><div><div class="hr-eyebrow">${esc(__("Payroll · restricted"))}</div><h1>${esc(__("Monthly pay sheet"))}</h1>` +
			`<div class="hr-muted">${esc(__("Review the month's pay, deductions and payment details."))}</div></div>` +
			`<button class="hr-btn hr-btn-primary" data-act="export">${esc(__("Export"))}</button></div>` +
			`<div class="hr-card"><div class="hr-tools" style="grid-template-columns:auto 1fr"><input type="month" class="hr-input" data-act="month" value="${esc(state.month)}" aria-label="${esc(__("Month"))}"><span></span></div>` +
			`<div style="background:var(--hr-tint);color:var(--hr-accent);padding:14px;border-radius:8px;margin-bottom:16px;font-size:13px;font-weight:500">` +
			`${esc(__("Sensitive payroll information · HR Manager / System Manager only"))}</div>` +
			(state.error ? `<p class="hr-muted">${esc(state.error)}</p>` :
				`<div class="hr-stats">${stat(__("Gross pay"), sum("total"))}${stat(__("MPF deduction"), sum("mpf_employee"))}${stat(__("Net pay"), sum("net"))}</div>` +
				`<div class="hr-scroll" style="margin-top:16px"><table><thead><tr>${head}</tr></thead><tbody>${state.rows.map(rowHtml).join("") || empty}</tbody></table></div>` +
				`<p class="hr-muted" style="margin-top:12px">${esc(__("All amounts in HK$"))}</p>`) + "</div>");
	}

	function load() {
		frappe.call({
			method: "happy_kitchen.hk_operations.pay_sheet_api.rows", args: { month: state.month },
			callback: (r) => { state.rows = r.message || []; state.error = ""; draw(); },
			error: () => { state.rows = []; state.error = __("Could not load the pay sheet."); draw(); },
		});
	}

	function exportCsv() {
		const cols = ["employee", "employee_name", "type", "hours", "rate", "basic", "ot_hours", "overtime", "total",
			"mpf_employee", "net", "mpf_employer", "bank_name", "bank_ac_no", "problems"];
		const q = (v) => `"${String(v == null ? "" : v).replace(/"/g, '""')}"`;
		const csv = "﻿" + [cols.join(",")].concat(state.rows.map((r) => cols.map((c) => q(r[c])).join(","))).join("\n");
		const a = document.createElement("a");
		a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
		a.download = `pay-sheet-${state.month}.csv`;
		a.click();
	}

	body.on("change", '[data-act="month"]', function () { if (this.value) { state.month = this.value; load(); } });
	body.on("click", '[data-act="export"]', exportCsv);
	load();
};
