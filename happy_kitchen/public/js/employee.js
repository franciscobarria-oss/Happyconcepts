// Employee form: live preview of the hourly labour cost (the server recalculates it on save,
// hk_operations/team_api.employee_validate) and the "Set clock-in PIN" button.
const HK_MPF_RATE = 0.05;
const HK_MPF_CAP = 1500;

function hk_preview_hourly_cost(frm) {
	const d = frm.doc;
	let cost = 0;
	if (d.hk_hourly_rate) cost = d.hk_hourly_rate * (1 + HK_MPF_RATE);
	else if (d.hk_monthly_base && d.hk_working_days && d.hk_hours_per_day) {
		const mpf = Math.min(d.hk_monthly_base * HK_MPF_RATE, HK_MPF_CAP);
		cost = (d.hk_monthly_base + mpf) / (d.hk_working_days * d.hk_hours_per_day);
	}
	if (frm.fields_dict.hk_hourly_cost) frm.set_value("hk_hourly_cost", Math.round(cost * 100) / 100);
}

function hk_fmt(v) {
	return v === null || v === undefined ? "-" : format_currency(v, "HKD");
}

// "Mark as left": ask for the last day, show what is owed, and only on confirm set Status = Left.
function hk_mark_left(frm, last_day) {
	const manager = frappe.user.has_role(["System Manager", "HR Manager"]);
	if (!manager) return frappe.msgprint(__("Only HR Manager or System Manager can mark someone as left."));
	frappe.prompt(
		[{ fieldname: "last_day", label: __("Last working day"), fieldtype: "Date", reqd: 1, default: last_day || frm.doc.relieving_date }],
		async ({ last_day }) => {
			let r;
			try {
				r = await frappe.xcall("happy_kitchen.hk_operations.leaver_api.preview", { employee: frm.doc.name, last_day });
			} catch (e) {
				return;
			}
			const rows = r.lines.map((l) => `<tr><td>${__(l.item)}</td><td class="text-right">${l.days}</td><td class="text-right">${hk_fmt(l.amount)}</td><td class="text-muted small">${frappe.utils.escape_html(l.note)}</td></tr>`).join("");
			const pay = r.salary_rows.map((x) => `<tr><td>${frappe.utils.escape_html(x.name)}</td><td class="text-right">${hk_fmt(x.total)}</td><td class="text-right">${hk_fmt(x.mpf_employee)}</td><td class="text-right">${hk_fmt(x.net)}</td></tr>`).join("") || `<tr><td colspan="4" class="text-muted">${__("No pay found for this month")}</td></tr>`;
			const warn = [];
			if (r.note) warn.push(r.note);
			if (r.allocations_after) warn.push(__("{0} leave allocation(s) start after the last day: check them.", [r.allocations_after]));
			if (r.leave_after) warn.push(__("{0} leave application(s) start after the last day: check them.", [r.leave_after]));
			const d = new frappe.ui.Dialog({
				title: __("Mark {0} as left", [r.employee_name]),
				size: "large",
				fields: [{ fieldtype: "HTML", fieldname: "body" }],
				primary_action_label: __("Confirm and mark as Left"),
				primary_action: async () => {
					d.disable_primary_action();
					try {
						await frappe.xcall("happy_kitchen.hk_operations.leaver_api.mark_left", { employee: frm.doc.name, last_day });
						d.hide();
						frappe.show_alert({ message: __("{0} is now marked as Left", [r.employee_name]), indicator: "green" });
						frm.reload_doc();
					} catch (e) {
						d.enable_primary_action();
					}
				},
				secondary_action_label: __("Cancel"),
				secondary_action: () => d.hide(),
			});
			d.fields_dict.body.$wrapper.html(`
				<p>${__("Last working day")}: <b>${frappe.datetime.str_to_user(r.last_day)}</b> &middot; ${__("Daily wage")}: ${hk_fmt(r.daily_wage)}</p>
				${warn.length ? `<div class="alert alert-warning">${warn.map(frappe.utils.escape_html).join("<br>")}</div>` : ""}
				<h6>${__("Leave owed")}</h6>
				<table class="table table-bordered"><thead><tr><th>${__("Item")}</th><th>${__("Days")}</th><th>${__("Amount")}</th><th>${__("Basis")}</th></tr></thead><tbody>${rows}
				<tr><th>${__("Leave total (estimate)")}</th><th></th><th class="text-right">${hk_fmt(r.leave_estimate)}</th><th></th></tr></tbody></table>
				<h6>${__("Final month salary")} (${r.month})</h6>
				<table class="table table-bordered"><thead><tr><th>${__("Line")}</th><th>${__("Total")}</th><th>${__("MPF (employee)")}</th><th>${__("Net")}</th></tr></thead><tbody>${pay}
				<tr><th>${__("Net pay for the month")}</th><th></th><th></th><th class="text-right">${hk_fmt(r.salary_net)}</th></tr></tbody></table>
				<p><b>${__("Total estimate")}: ${hk_fmt(r.total_estimate)}</b></p>
				<p class="text-muted small">${__("For HR and the payroll provider to check. Earlier months are taken as paid. Nothing is posted.")}</p>`);
			d.show();
		},
		__("Last working day"),
		__("Show what is owed")
	);
}

// Summary card above the tabs (Figma screens 03 and 04).
function hk_emp_head(frm) {
	frm.layout.wrapper.find(".hk-emp-head").remove();
	if (frm.is_new()) return;
	const d = frm.doc, e = frappe.utils.escape_html;
	const fact = (label, value) => `<div><small>${label}</small>${e(value || "-")}</div>`;
	frm.layout.wrapper.prepend(`<div class="hk-emp-head">
		<span class="pill ${d.status === "Active" ? "on" : ""}">${e(__(d.status))}</span>
		<h2>${e(d.employee_name)}</h2>
		<div class="sub">${e([d.designation, d.department].filter(Boolean).join(" · "))}</div>
		<div class="facts">${fact(__("Company"), d.company)}${fact(__("Employment"), d.employment_type && __(d.employment_type))}
		${fact(__("Joined"), d.date_of_joining && frappe.datetime.str_to_user(d.date_of_joining))}</div>
	</div>`);
}

frappe.ui.form.on("Employee", {
	status(frm) {
		// choosing Left in the Status box goes through the same prompt instead of saving straight away
		if (frm.is_new() || frm.doc.status !== "Left" || frm.hk_status_before === "Left") return;
		const back = frm.hk_status_before || "Active";
		frm.set_value("status", back);
		hk_mark_left(frm);
	},

	hk_monthly_base: hk_preview_hourly_cost,
	hk_hourly_rate: hk_preview_hourly_cost,
	hk_working_days: hk_preview_hourly_cost,
	hk_hours_per_day: hk_preview_hourly_cost,

	refresh(frm) {
		hk_emp_head(frm);
		frm.hk_status_before = frm.doc.status;
		if (!frm.is_new() && frm.doc.status !== "Left" && frappe.user.has_role(["System Manager", "HR Manager"])) {
			frm.add_custom_button(__("Mark as left"), () => hk_mark_left(frm));
		}
		if (frm.is_new() || !frappe.user.has_role(["System Manager", "HR Manager", "HR User"])) return;
		frm.add_custom_button(frm.doc.hk_pin_hash ? __("Change clock-in PIN") : __("Set clock-in PIN"), () => {
			frappe.prompt(
				[{ fieldname: "pin", label: __("4-digit PIN"), fieldtype: "Password", reqd: 1 }],
				async ({ pin }) => {
					if (!/^\d{4}$/.test(pin)) return frappe.msgprint(__("The PIN must be exactly 4 digits."));
					await frappe.xcall("happy_kitchen.hk_operations.team_api.set_clock_pin", { employee: frm.doc.name, pin });
					frappe.show_alert({ message: __("PIN set for {0}", [frm.doc.hk_short_name || frm.doc.employee_name]), indicator: "green" });
					frm.reload_doc();
				},
				__("Clock-in PIN"),
				__("Save PIN")
			);
		});
	},
});
