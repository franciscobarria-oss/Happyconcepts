// The HR menu's "Roster" entry is a web-address link, which the desk opens in a new tab. Keep it in
// this tab: go to HR home and scroll to the roster (the block listens for "hk-jump-roster").
document.addEventListener("click", (event) => {
	const link = event.target.closest && event.target.closest('a[href*="/desk/team?section=roster"]');
	if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey) return;
	event.preventDefault();
	event.stopImmediatePropagation();
	window.hk_jump_roster = true;
	if (!frappe.get_route().includes("Team")) frappe.set_route("team");
	window.dispatchEvent(new Event("hk-jump-roster"));
}, true);
