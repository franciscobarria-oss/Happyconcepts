// Staff Leave: today's balance of every kind of leave per person, with a staff filter and manual corrections.
frappe.pages["staff-leave"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Staff Leave"), single_column: true });
	const esc = (v) => frappe.utils.escape_html(String(v == null ? "" : v));
	const num = (v) => String(Math.round(v * 100) / 100);
	let data = null;

	const group = page.add_field({
		fieldname: "group", label: __("Staff"), fieldtype: "Select", default: "ft",
		options: [
			{ value: "ft", label: __("Full-time") },
			{ value: "pt", label: __("Part-time (passed 468, was 418)") },
			{ value: "inactive", label: __("Inactive staff") },
			{ value: "all", label: __("All active staff") },
		],
		change: () => draw(),
	});
	const body = $('<div class="hk-staff-leave" style="padding: var(--padding-md) 0"></div>').appendTo(page.main);
	page.set_primary_action(__("Refresh"), () => load());
	page.add_inner_button(__("Leave Allocations"), () => frappe.set_route("List", "Leave Allocation"));

	const cell = (row, type, value, extra) =>
		`<td class="text-right" style="white-space:nowrap">` +
		`<button class="btn btn-xs btn-default hk-edit" data-employee="${esc(row.employee)}" data-type="${esc(type)}"` +
		` title="${esc(__("Edit"))}">${value == null ? "–" : num(value)}</button>${extra || ""}</td>`;

	function draw() {
		if (!data) return;
		const wanted = group.get_value() || "ft";
		const rows = data.rows.filter((r) => (wanted === "all" ? r.status === "Active" : r.group === wanted));
		const head = [__("Staff"), "AL", __("AL can book today"), "SH", "SL"].concat(
			data.types.slice(2).map((t) => __(t)));
		const lines = rows.map((r) => {
			const leave = (t) => {
				const v = r.leave[t];
				const notes = v ? [v.taken ? __("taken {0}", [num(v.taken)]) : "",
					v.pending ? __("pending {0}", [num(v.pending)]) : ""].filter(Boolean).join(", ") : "";
				return cell(r, t, v ? v.balance : null, notes ? `<div class="text-muted small">${esc(notes)}</div>` : "");
			};
			const sh = r.sh == null ? '<td class="text-right">–</td>' : cell(r, "SH", r.sh);
			const as_of = r.as_of !== data.today ? ` · ${esc(__("as of {0}", [frappe.datetime.str_to_user(r.as_of)]))}` : "";
			return `<tr><td><a href="/desk/employee/${encodeURIComponent(r.employee)}">${esc(r.name)}</a>` +
				`<div class="text-muted small">${esc(r.full_name)}${as_of}</div></td>` +
				leave(data.types[0]) +
				`<td class="text-right">${r.al_can_book == null ? "–" : num(r.al_can_book)}</td>` +
				sh + leave(data.types[1]) + data.types.slice(2).map(leave).join("") + "</tr>";
		});
		body.html(
			`<p class="text-muted small">${esc(__("Balances today, {0}. Click a figure to change it.", [frappe.datetime.str_to_user(data.today)]))} ` +
			`${esc(__("SH is the statutory holidays still to come up to 31 March; earlier ones count as taken."))}</p>` +
			(rows.length
				? `<div style="overflow-x:auto"><table class="table table-bordered table-hover"><thead><tr>` +
				head.map((h, i) => `<th class="${i ? "text-right" : ""}">${esc(h)}</th>`).join("") +
				`</tr></thead><tbody>${lines.join("")}</tbody></table></div>`
				: `<p class="text-muted">${esc(__("No staff in this group."))}</p>`)
		);
	}

	body.on("click", ".hk-edit", function () {
		const employee = this.getAttribute("data-employee");
		const type = this.getAttribute("data-type");
		const row = data.rows.find((r) => r.employee === employee);
		const sh = type === "SH";
		const now = sh ? row.sh : row.leave[type] ? row.leave[type].balance : 0;
		const dialog = new frappe.ui.Dialog({
			title: `${row.name}: ${sh ? "SH" : __(type)}`,
			fields: [
				{ fieldname: "balance", fieldtype: "Float", label: __("New balance (days)"), reqd: 1, default: now },
				{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason for the change"), reqd: 1 },
			],
			primary_action_label: __("Save"),
			primary_action(values) {
				const method = "happy_kitchen.hk_operations.staff_leave_api." + (sh ? "set_sh" : "set_balance");
				const args = { employee, balance: values.balance, reason: values.reason };
				if (!sh) args.leave_type = type;
				frappe.call({ method, args, type: "POST", freeze: true }).then(() => {
					dialog.hide();
					load();
				});
			},
		});
		dialog.show();
	});

	function load() {
		frappe.call({ method: "happy_kitchen.hk_operations.staff_leave_api.get_data", freeze: true }).then((r) => {
			data = r.message;
			draw();
		});
	}
	$(wrapper).on("show", load);
	load();
};
