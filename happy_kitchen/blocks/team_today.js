// Custom HTML Block "HK Team Today": the daily HR overview. All figures come from
// hk_operations/hr_daily_api.overview (rules in hr_daily.py), which checks the HR roles on the server.
(async () => {
	const $ = (sel) => root_element.querySelector(sel);
	const esc = (v) => frappe.utils.escape_html(String(v == null ? "" : v));
	const money = (v) => "HK$" + Math.round(v).toLocaleString();
	const hm = (dt) => (dt ? String(dt).slice(11, 16) : "");
	const API = "happy_kitchen.hk_operations.hr_daily_api.";
	const initials = (name) => esc(String(name).slice(0, 2).toUpperCase());
	const STATE = {
		missing: ["✕", "Not clocked in", "bad"], in: ["●", "Clocked in", "ok"],
		done: ["✓", "Finished", "ok"], upcoming: ["○", "Not started", ""],
	};
	let busy = false;

	function showError(text) {
		const e = $(".error");
		e.hidden = !text;
		e.textContent = text || "";
	}

	function card(label, value, note, cls) {
		return `<div class="card m"><p class="l">${label}</p><p class="v">${value}</p><p class="s ${cls || ""}">${note}</p></div>`;
	}

	function rosterRow(r) {
		const [icon, label, tone] = STATE[r.state];
		const when = r.state === "missing" ? ` ${hm(r.start)}` : r.in_time ? ` ${hm(r.in_time)}` : "";
		return `<div class="rrow"><div class="grow"><b>${esc(r.name)}</b><span class="s"> ${esc(r.shift)} ${hm(r.start)}–${hm(r.end)}</span></div>` +
			`<span class="chip ${tone}"><span aria-hidden="true">${icon}</span> ${label}${when}</span></div>`;
	}

	function draw(o) {
		const c = o.counts;
		$(".date").textContent = moment(o.today).format("dddd D MMMM");
		$(".asof").textContent = `${__("as of")} ${hm(o.now)}`;
		$(".metrics").innerHTML =
			card("Active staff", c.active, "All employment types") +
			card("Scheduled today 今日當值", c.scheduled, c.on_leave ? `${c.on_leave} on approved time off · ${c.not_scheduled} off` : `${c.not_scheduled} off (not scheduled)`) +
			card("Clocked in 已打卡", `${c.clocked_in} <span>of ${c.scheduled}</span>`, c.missing ? `${c.missing} not in yet: review` : c.scheduled ? "Everyone on time" : "No shifts to check", c.missing ? "warn" : "") +
			card("Needs attention", c.attention, c.attention ? "Requests and checks below" : "You're all caught up");

		const miss = o.roster.filter((r) => r.state === "missing");
		$(".exceptions").innerHTML = miss.length
			? `<div class="alert"><b>Not clocked in (${miss.length})</b>` + miss.map((r) =>
				`<div class="row"><div class="av warn">${initials(r.name)}</div><div class="grow"><p>${esc(r.name)} · ${esc(r.shift)} ${hm(r.start)}–${hm(r.end)}</p>` +
				`<p class="s">No clock-in recorded since ${hm(r.start)} (${r.minutes_late} min). For review only: this does not mark an absence.</p></div>` +
				`<a class="small" href="/desk/employee-checkin?employee=${encodeURIComponent(r.employee)}">View clock-ins</a></div>`).join("") + "</div>"
			: "";

		const items = [];
		for (const l of o.leave) {
			items.push(`<div class="row" data-leave="${esc(l.name)}"><div class="av">${initials(l.name_short)}</div>` +
				`<div class="grow"><p>${esc(l.name_short)} · ${esc(l.leave_type)}</p><p class="s">${frappe.datetime.str_to_user(l.from_date)} – ${frappe.datetime.str_to_user(l.to_date)} · ${l.total_leave_days} day(s)</p></div>` +
				`<button class="small" data-act="Approved">Approve</button><button class="small" data-act="Rejected">Reject</button></div>`);
		}
		for (const t of o.overtime) {
			items.push(`<div class="row"><div class="av">${initials(t.name_short)}</div><div class="grow"><p>${esc(t.name_short)} · Overtime</p>` +
				`<p class="s">${frappe.datetime.str_to_user(t.date)} · ${t.hours} h · Draft, waiting for approval</p></div>` +
				`<a class="small" href="/desk/overtime-entry/${encodeURIComponent(t.name)}">Review</a></div>`);
		}
		for (const t of o.certs) {
			items.push(`<div class="row"><div class="av warn">${initials(t.name_short)}</div><div class="grow"><p>${esc(t.name_short)} · hygiene cert</p>` +
				`<p class="s ${t.days < 0 ? "warn" : ""}">${t.days < 0 ? "Expired " + -t.days + " days ago" : "Expires in " + t.days + " days"}</p></div>` +
				`<a class="small" href="/desk/employee/${encodeURIComponent(t.employee)}">Update</a></div>`);
		}
		$(".waiting").innerHTML = items.length ? items.join("") : (miss.length ? "" : `<p class="s">Nothing needs a decision. New requests will appear here.</p>`);

		const rows = o.roster;
		$(".preview").innerHTML = rows.length ? rows.slice(0, 8).map(rosterRow).join("") : `<p class="s">No shifts on the roster today.</p>`;
		$(".notes").textContent = rows.length > 8 ? `Showing 8 of ${rows.length}. Open the full roster for everyone. Off means not scheduled.` : "Off means not scheduled: it is not absence or leave.";
		$(".costs").innerHTML =
			`<div class="line"><span>Today<small>${o.costs.hours_today} planned hours</small></span><b>${money(o.costs.today)}</b></div>` +
			`<div class="line"><span>This week<small>Planned from the roster</small></span><b>${money(o.costs.week)}</b></div>`;
	}

	async function load() {
		try {
			draw(await frappe.xcall(API + "overview"));
			showError("");
		} catch (e) {
			showError("Couldn't load today's overview. Check your connection and refresh. You may not have access to this screen.");
		}
	}

	root_element.addEventListener("click", async (ev) => {
		const btn = ev.target.closest("button[data-act]");
		if (btn) {
			if (busy) return; // one decision at a time
			busy = true;
			const row = btn.closest("[data-leave]");
			row.querySelectorAll("button").forEach((b) => (b.disabled = true));
			try {
				const doc = (await frappe.call("frappe.client.get", { doctype: "Leave Application", name: row.dataset.leave })).message;
				doc.status = btn.dataset.act;
				await frappe.call("frappe.client.submit", { doc });
				frappe.show_alert({ message: btn.dataset.act === "Approved" ? "Time off approved" : "Time off rejected", indicator: "green" });
				await load();
			} catch (e) {
				row.querySelectorAll("button").forEach((b) => (b.disabled = false));
				showError("That request wasn't changed. It may already have been decided or you may not have permission. Refresh to see its current state.");
			} finally { busy = false; }
			return;
		}
		if (ev.target.closest(".book")) return hk_book_time_off(load);
	});

	window.hk_book_time_off = async function (after) {
		const emps = await frappe.db.get_list("Employee", { filters: { status: "Active" }, fields: ["name", "employee_name", "hk_short_name"], limit: 200 });
		const d = new frappe.ui.Dialog({
			title: "Book time off",
			fields: [
				{ fieldname: "employee", label: "Who", fieldtype: "Select", reqd: 1,
				  options: emps.map((e) => ({ value: e.name, label: `${e.hk_short_name || ""} (${e.employee_name})` })) },
				{ fieldname: "leave_type", label: "Type", fieldtype: "Select", reqd: 1, default: "Annual Leave",
				  options: ["Annual Leave", "Sick Leave", "Leave Without Pay"] },
				{ fieldname: "from_date", label: "From", fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
				{ fieldname: "to_date", label: "To", fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
				{ fieldname: "half_day", label: "Half day", fieldtype: "Check" },
				{ fieldname: "reason", label: "Note", fieldtype: "Small Text" },
			],
			primary_action_label: "Book",
			async primary_action(v) {
				if (v.to_date < v.from_date) return frappe.msgprint("The end date is before the start date.");
				if (busy) return;
				busy = true;
				try {
					await frappe.call("frappe.client.insert", { doc: {
						doctype: "Leave Application", employee: v.employee, leave_type: v.leave_type, company: frappe.defaults.get_default("company"),
						from_date: v.from_date, to_date: v.to_date, half_day: v.half_day ? 1 : 0,
						half_day_date: v.half_day ? v.from_date : null, description: v.reason, status: "Approved", docstatus: 1,
					} });
					d.hide();
					frappe.show_alert({ message: "Time off booked", indicator: "green" });
					after && after();
				} finally { busy = false; }
			},
		});
		d.show();
	};

	window.__hkTodayLoad = load;
	if (!window.__hkTodayBound) {
		window.addEventListener("hk-roster-changed", () => window.__hkTodayLoad && window.__hkTodayLoad());
		window.__hkTodayBound = true;
	}
	clearInterval(window.__hkTodayTimer);
	window.__hkTodayTimer = setInterval(() => root_element.isConnected !== false && load(), 120000);
	await load();
})();
