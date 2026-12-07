// Roster page: the full week and day roster. The roster itself is the block "team_roster" (blocks/team_roster.*),
// loaded from the server so there is one copy of it, and run inside its own shadow root like on a workspace.
frappe.pages["hr-roster"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Roster"), single_column: true });
	page.add_inner_button(__("Daily overview"), () => frappe.set_route("team"));
	const host = $('<div class="hk-roster-host"></div>').appendTo(page.main)[0];
	let started = false;
	$(wrapper).on("show", () => {
		if (started) return;
		started = true;
		frappe.call({ method: "happy_kitchen.hk_operations.hr_daily_api.roster_block" }).then((r) => {
			const block = r.message || {};
			const root = host.attachShadow({ mode: "open" });
			root.innerHTML = `<style>.btn{border:1px solid #e5e6e8;border-radius:6px;background:#fff;padding:4px 10px;cursor:pointer;min-height:32px}.btn-primary{background:#a43422;color:#fff}</style><style>${block.style || ""}</style>${block.html || ""}`;
			new Function("root_element", block.script || "")(root);
		}).catch(() => {
			started = false;
			frappe.msgprint(__("Couldn't load the roster. Reload the page to try again."));
		});
	});
};
