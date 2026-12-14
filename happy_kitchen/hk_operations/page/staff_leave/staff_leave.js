// Staff Leave (HR redesign): today's balances per person, and an "Adjust leave balance" screen.
// Styles: public/css/hr_design.css (.hk-hr).
frappe.pages["staff-leave"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Leave balances"), single_column: true });
	const esc = (v) => frappe.utils.escape_html(String(v == null ? "" : v));
	const num = (v) => String(Math.round(v * 100) / 100);
	const PER_PAGE = 8;
	const GROUPS = [["ft", __("Full-time")], ["pt", __("Part-time")],
		["inactive", __("Inactive staff")], ["all", __("All active staff")]];
	const state = { group: "ft", department: "", search: "", page: 1, adjust: null };
	let data = null;
	const body = $('<div class="hk-hr"></div>').appendTo(page.main);

	const typeName = (t) => (t === "SH" ? __("Statutory holidays") : __(t));
	const balanceOf = (row, type) => (type === "SH" ? row.sh : row.leave[type] ? row.leave[type].balance : null);
	const show = (v) => (v == null ? "—" : num(v));
	const option = (value, label, chosen) =>
		`<option value="${esc(value)}"${value === chosen ? " selected" : ""}>${esc(label)}</option>`;

	function filtered() {
		const q = state.search.trim().toLowerCase();
		return data.rows.filter((r) =>
			(state.group === "all" ? r.status === "Active" : r.group === state.group) &&
			(!state.department || r.department === state.department) &&
			(!q || `${r.name} ${r.full_name} ${r.employee}`.toLowerCase().includes(q)));
	}

	function rowHtml(r) {
		const others = data.types.slice(2).filter((t) => r.leave[t])
			.map((t) => `${__(t)}: ${num(r.leave[t].balance)}`).join(" · ");
		const note = (t) => {
			const v = r.leave[t];
			const text = v ? [v.taken ? __("taken {0}", [num(v.taken)]) : "",
				v.pending ? __("pending {0}", [num(v.pending)]) : ""].filter(Boolean).join(", ") : "";
			return text ? `<div class="hr-muted">${esc(text)}</div>` : "";
		};
		const cell = (t, cls) => `<td class="${cls || ""}">${show(balanceOf(r, t))}${note(t)}</td>`;
		const asOf = r.as_of !== data.today ? ` · ${__("as of {0}", [frappe.datetime.str_to_user(r.as_of)])}` : "";
		const tag = r.group === "pt" ? ` <span class="hr-pill" title="${esc(__("Continuous contract: 68 hours in 4 weeks"))}">` +
			`${esc(r.continuous === "Reached" ? __("PT · 468 reached") : r.continuous === "Close" ? __("PT · 468 close") :
				r.continuous === "Below" ? __("PT · 468 below") : __("PT · 468 not calculated"))}</span>` : "";
		return `<tr><td><a href="/desk/employee/${encodeURIComponent(r.employee)}">${esc(r.name)}</a>${tag}` +
			`<div class="hr-muted">${esc(r.employee + asOf)}</div>` +
			(others ? `<div class="hr-muted hr-others">${esc(others)}</div>` : "") + "</td>" +
			cell(data.types[0]) + `<td class="hr-book">${show(r.al_can_book)}</td><td>${show(r.sh)}</td>` +
			cell(data.types[1]) + data.types.slice(2).map((t) => cell(t, "hr-extra")).join("") +
			`<td><button class="hr-btn" data-adjust="${esc(r.employee)}">${esc(__("Adjust"))}</button></td></tr>`;
	}

	function tableHtml() {
		const rows = filtered();
		const pages = Math.max(1, Math.ceil(rows.length / PER_PAGE));
		state.page = Math.min(state.page, pages);
		const from = (state.page - 1) * PER_PAGE;
		const part = rows.slice(from, from + PER_PAGE);
		if (!rows.length) return `<p class="hr-muted">${esc(__("No staff in this group."))}</p>`;
		const head = [__("Staff"), __("Annual"), __("Can book today"), __("Statutory"), __("Sick")]
			.map((h) => `<th>${esc(h)}</th>`).join("") +
			data.types.slice(2).map((t) => `<th class="hr-extra">${esc(__(t))}</th>`).join("") +
			`<th>${esc(__("Action"))}</th>`;
		const buttons = Array.from({ length: pages }, (_x, i) =>
			`<button class="hr-btn" data-page="${i + 1}"${i + 1 === state.page ? ' aria-current="page"' : ""}>${i + 1}</button>`);
		return `<div class="hr-scroll"><table><thead><tr>${head}</tr></thead><tbody>${part.map(rowHtml).join("")}</tbody></table></div>` +
			`<div class="hr-foot"><span class="hr-muted">${esc(__("Showing {0}-{1} of {2} staff", [from + 1, from + part.length, rows.length]))}</span>` +
			(pages > 1 ? `<span class="hr-pages">${buttons.join("")}</span>` : "") + "</div>";
	}

	function drawList() {
		const departments = [...new Set(data.rows.map((r) => r.department).filter(Boolean))].sort();
		const stat = (label, value) => `<div class="hr-card"><span class="hr-muted">${esc(label)}</span><strong>${esc(value)}</strong></div>`;
		body.html(
			`<div class="hr-head"><div><div class="hr-eyebrow">${esc(__("Leave management"))}</div>` +
			`<h1>${esc(__("Leave, without the guesswork."))}</h1>` +
			`<div class="hr-muted">${esc(__("Compare balances and make accountable adjustments."))}</div></div>` +
			`<button class="hr-btn hr-btn-primary" data-go="allocations">${esc(__("Leave Allocations"))}</button></div>` +
			`<div class="hr-stats">${stat(__("Balances as of today"), frappe.datetime.str_to_user(data.today))}` +
			`${stat(__("Employment filter"), GROUPS.find((g) => g[0] === state.group)[1])}${stat(__("Balance unit"), __("Days"))}</div>` +
			`<div class="hr-card"><div class="hr-tools">` +
			`<input class="hr-input" type="search" data-search placeholder="${esc(__("Search employee"))}" aria-label="${esc(__("Search employee"))}" value="${esc(state.search)}">` +
			`<select class="hr-input" data-filter="group" aria-label="${esc(__("Employment filter"))}">${GROUPS.map((g) => option(g[0], g[1], state.group)).join("")}</select>` +
			`<select class="hr-input" data-filter="department" aria-label="${esc(__("Department"))}">${option("", __("All departments"), state.department)}${departments.map((d) => option(d, d, state.department)).join("")}</select>` +
			`</div><div data-table>${tableHtml()}</div></div>` +
			`<div class="hr-card"><h3>${esc(__("Know what's available"))}</h3><div class="hr-muted">` +
			`${esc(__("Annual is the recorded balance. Can book today is the amount that can be requested now."))} ` +
			`${esc(__("SH is the statutory holidays still to come up to 31 March; earlier ones count as taken."))}</div></div>`);
	}

	function drawAdjust() {
		const row = data.rows.find((r) => r.employee === state.adjust.employee);
		const type = state.adjust.type;
		const current = balanceOf(row, type) || 0;
		const types = [data.types[0], "SH", ...data.types.slice(1)].filter((t) => t !== "SH" || row.sh != null);
		const step = (n, title, text) => `<div class="hr-step"><b>0${n}</b><strong>${esc(title)}</strong><div class="hr-muted">${esc(text)}</div></div>`;
		body.html(
			`<div class="hr-head"><div><button class="hr-link" data-go="list">← ${esc(__("Leave balances"))} / ${esc(row.name)}</button>` +
			`<h1>${esc(__("Adjust leave balance"))}</h1><div class="hr-muted">${esc(__("A clear reason. A traceable change."))}</div></div></div>` +
			`<div class="hr-adjust"><form class="hr-card" novalidate><h2>${esc(row.name)}</h2><div class="hr-muted">${esc(row.employee)}</div>` +
			`<div style="margin-top:12px"><label for="hr-type">${esc(__("Leave Type"))}</label><select id="hr-type" class="hr-input">${types.map((t) => option(t, typeName(t), type)).join("")}</select></div>` +
			`<div class="hr-two"><div><label>${esc(__("Current balance"))}</label><div class="hr-input hr-current">${esc(__("{0} days", [num(current)]))}</div></div>` +
			`<div><label for="hr-new">${esc(__("New balance (days)"))} *</label><input id="hr-new" class="hr-input" type="number" min="0" step="0.5" inputmode="decimal" value="${num(current)}"></div></div>` +
			`<div class="hr-change" aria-live="polite"><span data-diff></span><span data-result></span></div>` +
			`<label for="hr-reason">${esc(__("Reason for the change"))} *</label><textarea id="hr-reason" class="hr-input" placeholder="${esc(__("Explain why this balance needs to change..."))}"></textarea>` +
			`<div class="hr-muted">${esc(__("Required. This reason is kept in the record's history."))}</div>` +
			`<div class="hr-actions"><button type="button" class="hr-btn" data-go="list">${esc(__("Cancel"))}</button>` +
			`<button type="submit" class="hr-btn hr-btn-primary" data-save disabled>${esc(__("Save adjustment"))}</button></div>` +
			`<div class="hr-muted">${esc(__("Enter a different balance and a reason to enable saving."))}</div></form>` +
			`<div class="hr-card"><h3>${esc(__("Before you save"))}</h3>` +
			step(1, __("Check the leave type"), __("You are changing the balance, not the amount that can be booked today.")) +
			step(2, __("Explain the adjustment"), __("Include the correction or allocation that caused the change.")) +
			step(3, __("Keep a clear record"), __("Who changed it, when and why is noted on the employee record.")) +
			`</div></div><h3>${esc(__("The balance stays unchanged until you save."))}</h3>`);
		check();
	}

	function values() {
		const raw = body.find("#hr-new").val();
		const balance = raw === "" ? NaN : Number(raw);
		return { balance, reason: String(body.find("#hr-reason").val() || "").trim() };
	}

	function check() {
		const row = data.rows.find((r) => r.employee === state.adjust.employee);
		const current = balanceOf(row, state.adjust.type) || 0;
		const v = values();
		const valid = Number.isFinite(v.balance) && v.balance >= 0;
		const diff = valid ? Math.round((v.balance - current) * 100) / 100 : 0;
		body.find("[data-diff]").text(__("Change: {0} days", [(diff > 0 ? "+" : "") + num(diff)]));
		body.find("[data-result]").text(__("Resulting balance: {0} days", [num(valid ? v.balance : current)]));
		body.find("[data-save]").prop("disabled", state.saving || !valid || diff === 0 || !v.reason);
	}

	function draw() {
		if (!data) return;
		if (state.adjust) drawAdjust();
		else drawList();
	}

	body.on("input", "[data-search]", function () {
		state.search = this.value;
		state.page = 1;
		body.find("[data-table]").html(tableHtml()); // keep the cursor in the search box
	});
	body.on("change", "[data-filter]", function () {
		state[this.getAttribute("data-filter")] = this.value;
		state.page = 1;
		drawList();
	});
	body.on("click", "[data-page]", function () {
		state.page = Number(this.getAttribute("data-page"));
		body.find("[data-table]").html(tableHtml());
	});
	body.on("click", "[data-adjust]", function () {
		state.adjust = { employee: this.getAttribute("data-adjust"), type: data.types[0] };
		draw();
		window.scrollTo(0, 0);
	});
	body.on("click", "[data-go]", function () {
		if (this.getAttribute("data-go") === "allocations") return frappe.set_route("List", "Leave Allocation");
		state.adjust = null;
		draw();
	});
	body.on("change", "#hr-type", function () {
		state.adjust.type = this.value;
		draw();
	});
	body.on("input", "#hr-new, #hr-reason", check);
	body.on("submit", "form", function (event) {
		event.preventDefault();
		if (body.find("[data-save]").prop("disabled")) return;
		const type = state.adjust.type;
		const v = values();
		const method = "happy_kitchen.hk_operations.staff_leave_api." + (type === "SH" ? "set_sh" : "set_balance");
		const args = { employee: state.adjust.employee, balance: v.balance, reason: v.reason };
		if (type !== "SH") args.leave_type = type;
		state.saving = true; // one save at a time
		check();
		frappe.call({ method, args, type: "POST", freeze: true })
			.then(() => {
				state.adjust = null;
				load();
			})
			.always(() => {
				state.saving = false;
				if (state.adjust) check();
			});
	});

	function load() {
		frappe.call({ method: "happy_kitchen.hk_operations.staff_leave_api.get_data", freeze: true }).then((r) => {
			data = r.message;
			draw();
		});
	}
	page.set_secondary_action(__("Refresh"), () => load());
	// coming back to the page reloads, but never wipes a half-typed adjustment
	$(wrapper).on("show", () => { if (!state.adjust) load(); });
	load();
};
