// Staff Directory (HR redesign): counts, search, filters and a paged list. Reads through the standard
// list API, so people only see the records their role allows. Styles: public/css/hr_design.css (.hk-hr).
frappe.pages["staff-directory"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Staff Directory"), single_column: true });
	const esc = (v) => frappe.utils.escape_html(String(v == null ? "" : v));
	const PER_PAGE = 10;
	const state = { search: "", department: "", type: "", status: "Active", page: 1 };
	let rows = null;
	const body = $('<div class="hk-hr"></div>').appendTo(page.main);

	const option = (value, label, chosen) =>
		`<option value="${esc(value)}"${value === chosen ? " selected" : ""}>${esc(label)}</option>`;
	const unique = (key) => [...new Set(rows.map((r) => r[key]).filter(Boolean))].sort();
	const select = (key, label, all, values) =>
		`<select class="hr-input" data-filter="${key}" aria-label="${esc(label)}">${option("", all, state[key])}` +
		`${values.map((v) => option(v, __(v), state[key])).join("")}</select>`;

	function filtered() {
		const q = state.search.trim().toLowerCase();
		return rows.filter((r) =>
			(!state.department || r.department === state.department) &&
			(!state.type || r.employment_type === state.type) &&
			(!state.status || r.status === state.status) &&
			(!q || `${r.employee_name} ${r.hk_short_name || ""} ${r.name}`.toLowerCase().includes(q)));
	}

	function rowHtml(r) {
		const url = `/desk/employee/${encodeURIComponent(r.name)}`;
		const under = [r.department, r.designation].filter(Boolean).join(" · ");
		const dash = (v) => (v ? esc(v) : "—");
		return `<tr><td><a href="${url}">${esc(r.employee_name)}</a><div class="hr-muted">${esc(r.name)}</div>` +
			(under ? `<div class="hr-muted hr-others">${esc(under)}</div>` : "") + "</td>" +
			`<td><span class="hr-chip${r.status === "Active" ? " hr-chip-ok" : ""}">${esc(__(r.status))}</span></td>` +
			`<td class="hr-extra">${dash(r.department)}</td><td>${dash(r.employment_type)}</td>` +
			`<td class="hr-extra">${dash(r.designation)}</td>` +
			`<td><a class="hr-open" href="${url}" aria-label="${esc(__("Open {0}", [r.employee_name]))}">→</a></td></tr>`;
	}

	function tableHtml() {
		const found = filtered();
		if (!found.length) return `<p class="hr-muted">${esc(__("No staff match these filters."))}</p>`;
		const pages = Math.ceil(found.length / PER_PAGE);
		state.page = Math.min(Math.max(1, state.page), pages);
		const from = (state.page - 1) * PER_PAGE;
		const part = found.slice(from, from + PER_PAGE);
		const head = `<th>${esc(__("Employee"))}</th><th>${esc(__("Status"))}</th><th class="hr-extra">${esc(__("Department"))}</th>` +
			`<th>${esc(__("Type"))}</th><th class="hr-extra">${esc(__("Designation"))}</th><th></th>`;
		const buttons = Array.from({ length: pages }, (_x, i) =>
			`<button class="hr-btn" data-page="${i + 1}"${i + 1 === state.page ? ' aria-current="page"' : ""}>${i + 1}</button>`);
		return `<div class="hr-scroll"><table><thead><tr>${head}</tr></thead><tbody>${part.map(rowHtml).join("")}</tbody></table></div>` +
			`<div class="hr-foot"><span class="hr-muted">${esc(__("Showing {0}-{1} of {2} staff", [from + 1, from + part.length, found.length]))}</span>` +
			(pages > 1 ? `<span class="hr-pages">${buttons.join("")}</span>` : "") + "</div>";
	}

	function draw() {
		const active = rows.filter((r) => r.status === "Active").length;
		const stat = (n, label) => `<div class="hr-card hr-count"><strong>${n}</strong><span class="hr-muted">${esc(label)}</span></div>`;
		body.html(
			`<div class="hr-head"><div><div class="hr-eyebrow">${esc(__("People"))}</div>` +
			`<h1>${esc(__("Your people. One place."))}</h1>` +
			`<div class="hr-muted">${esc(__("Manage your team's details, employment and access."))}</div></div>` +
			(frappe.model.can_create("Employee")
				? `<button class="hr-btn hr-btn-primary" data-add>+ ${esc(__("Add employee"))}</button>` : "") + "</div>" +
			`<div class="hr-stats">${stat(rows.length, __("Total staff"))}${stat(active, __("Active employees"))}` +
			`${stat(rows.length - active, __("Inactive employees"))}</div>` +
			`<div class="hr-card"><div class="hr-tools hr-tools-4">` +
			`<input class="hr-input" type="search" data-search placeholder="${esc(__("Search name or employee ID"))}" aria-label="${esc(__("Search name or employee ID"))}" value="${esc(state.search)}">` +
			select("department", __("Department"), __("All departments"), unique("department")) +
			select("type", __("Type"), __("All types"), unique("employment_type")) +
			select("status", __("Status"), __("All statuses"), unique("status")) +
			`</div><div data-table>${tableHtml()}</div></div>`);
	}

	const redrawTable = () => body.find("[data-table]").html(tableHtml());
	body.on("input", "[data-search]", function () {
		state.search = this.value;
		state.page = 1;
		redrawTable(); // keeps the cursor in the search box
	});
	body.on("change", "[data-filter]", function () {
		state[this.getAttribute("data-filter")] = this.value;
		state.page = 1;
		redrawTable();
	});
	body.on("click", "[data-page]", function () {
		state.page = Number(this.getAttribute("data-page"));
		redrawTable();
	});
	body.on("click", "[data-add]", () => frappe.new_doc("Employee"));

	function load() {
		frappe.db.get_list("Employee", {
			fields: ["name", "employee_name", "hk_short_name", "status", "department", "employment_type", "designation"],
			order_by: "employee_name asc",
			limit: 1000,
		}).then((list) => {
			rows = list;
			draw();
		});
	}
	page.set_secondary_action(__("Refresh"), () => load());
	page.add_inner_button(__("Standard list"), () => frappe.set_route("List", "Employee"));
	$(wrapper).on("show", load); // coming back from a record shows its latest details
	load();
};
