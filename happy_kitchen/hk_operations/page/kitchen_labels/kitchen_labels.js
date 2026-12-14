// Copyright (c) 2026, Happy Kitchen and contributors
// Tablet screen: pick a label template, fill the typed fields, see the exact label, press Print.
(() => {
const API = "happy_kitchen.hk_operations.label_custom.";
const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));

function css() {
	if (document.getElementById("hkl-css")) return;
	$(`<style id="hkl-css">
	.hkl { max-width: 900px; margin: 0 auto; padding-bottom: 80px; }
	.hkl-tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; margin: 12px 0; }
	.hkl-tile { text-align: left; min-height: 72px; padding: 12px 16px; border-radius: 14px; border: 2px solid var(--border-color); background: var(--card-bg); font-size: 18px; font-weight: 600; }
	.hkl-tile.on { border-color: var(--primary); }
	.hkl-tile small { display: block; font-weight: 400; color: var(--text-muted); }
	.hkl-input { min-height: 56px; font-size: 20px; padding: 8px 14px; border-radius: 12px; border: 1px solid var(--border-color); background: var(--control-bg); width: 100%; }
	.hkl-card { border: 1px solid var(--border-color); border-radius: 14px; padding: 16px; background: var(--card-bg); margin: 12px 0; }
	.hkl-lbl { font-size: 14px; color: var(--text-muted); margin: 10px 0 4px; }
	.hkl-row { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin: 12px 0; }
	.hkl-step button { width: 56px; height: 56px; border-radius: 12px; font-size: 28px; border: 1px solid var(--border-color); background: var(--card-bg); }
	.hkl-step span { display: inline-block; min-width: 56px; text-align: center; font-size: 26px; font-weight: 700; }
	.hkl-go { width: 100%; min-height: 66px; font-size: 22px; border-radius: 14px; }
	.hkl-prev { background: #fff; border: 1px solid var(--border-color); padding: 8px; text-align: center; }
	.hkl-prev img { max-width: 100%; max-height: 420px; image-rendering: auto; }
	.hkl-msg { font-size: 18px; margin-top: 12px; }
	.hkl-muted { color: var(--text-muted); }
	</style>`).appendTo("head");
}

frappe.pages["kitchen-labels"].on_page_load = function (wrapper) {
	frappe.ui.make_app_page({ parent: wrapper, title: __("Print Labels"), single_column: true });
	css();
	wrapper.hkl = new Labels(wrapper);
};
frappe.pages["kitchen-labels"].on_page_show = (wrapper) => wrapper.hkl.show();

class Labels {
	constructor(wrapper) {
		this.$b = $(wrapper).find(".layout-main-section");
		this.tpl = null; this.item = null; this.copies = 1; this.values = {};
		this.$b.html(`<div class="hkl"><div class="hkl-tiles"></div><div class="hkl-form"></div></div>`);
	}
	async show() {
		this.templates = await frappe.xcall(API + "list_templates");
		const $t = this.$b.find(".hkl-tiles").empty();
		if (!this.templates.length) {
			$t.html(`<p class="hkl-muted">${__("No label templates yet. A manager makes them in the Label Editor.")}</p>`);
			return;
		}
		this.templates.forEach((t) => {
			$(`<button class="hkl-tile" data-n="${esc(t.name)}">${esc(t.name)}<small>${esc(t.width_mm)} × ${esc(t.height_mm)} mm</small></button>`)
				.on("click", () => this.choose(t)).appendTo($t);
		});
		const want = frappe.route_options && this.templates.find((t) => t.name === frappe.route_options.template);
		frappe.route_options = null;
		if (want) return this.choose(want);
		if (this.tpl) this.choose(this.templates.find((t) => t.name === this.tpl.name) || this.templates[0], true);
	}
	choose(t, keep) {
		this.tpl = t;
		if (!keep) { this.item = null; this.values = {}; this.copies = 1; t.inputs.forEach((i) => { this.values[i.key] = i.kind === "date" && i.default === "today" ? this.dmy(frappe.datetime.get_today()) : i.default || ""; }); }
		this.$b.find(".hkl-tile").removeClass("on").filter(`[data-n="${CSS.escape(t.name)}"]`).addClass("on");
		this.form();
	}
	form() {
		const t = this.tpl;
		const fields = t.inputs.map((i) => `<div class="hkl-lbl">${esc(i.label)}</div>${
			i.kind === "multiline"
				? `<textarea class="hkl-input" data-k="${esc(i.key)}" rows="3">${esc(this.values[i.key])}</textarea>`
				: `<input class="hkl-input" data-k="${esc(i.key)}" type="${i.kind === "date" ? "date" : i.kind === "number" ? "number" : "text"}" value="${esc(i.kind === "date" ? this.iso(this.values[i.key]) : this.values[i.key])}">`}`).join("");
		this.$b.find(".hkl-form").html(`<div class="hkl-card">
			${t.uses_item ? `<div class="hkl-lbl">${__("Product")}</div><input class="hkl-input hkl-q" type="search" placeholder="${__("Search a product")}" value="${esc(this.item ? this.item.item_name : "")}"><div class="hkl-tiles hkl-found"></div>` : ""}
			${fields}
			<div class="hkl-row hkl-step"><b>${__("Copies")}</b><button data-d="-1">−</button><span class="hkl-n">${this.copies}</span><button data-d="1">+</button><button data-d="10" style="width:auto;padding:0 14px;font-size:18px">+10</button></div>
		</div>
		<div class="hkl-card"><div class="hkl-prev"><span class="hkl-muted">${__("Preview")}</span></div></div>
		<button class="btn btn-primary hkl-go">${__("Print")}</button>
		<button class="btn btn-default hkl-go hkl-here" style="margin-top:10px">${__("Print on this tablet")}</button><div class="hkl-msg"></div>`);
		const $f = this.$b.find(".hkl-form");
		let timer;
		$f.on("input", ".hkl-input[data-k]", (e) => { this.values[e.target.dataset.k] = this.fmt(e.target); clearTimeout(timer); timer = setTimeout(() => this.preview(), 300); });
		$f.on("click", ".hkl-step button", (e) => {
			const d = Number(e.currentTarget.dataset.d);
			this.copies = Math.max(1, Math.min(200, this.copies + d));
			$f.find(".hkl-n").text(this.copies);
		});
		$f.find(".hkl-go").not(".hkl-here").on("click", () => this.print());
		$f.find(".hkl-here").on("click", () => this.printHere());
		let st;
		$f.find(".hkl-q").on("input", (e) => { clearTimeout(st); st = setTimeout(() => this.search(e.target.value), 250); });
		this.preview();
	}
	dmy(iso) { const [y, m, d] = iso.split("-"); return `${d}/${m}/${y}`; }
	iso(dmy) { const p = (dmy || "").split("/"); return p.length === 3 ? `${p[2]}-${p[1]}-${p[0]}` : ""; }
	fmt(el) {  // dates are typed as yyyy-mm-dd by the date picker; the label shows dd/mm/yyyy
		if (el.type === "date") return el.value ? this.dmy(el.value) : "";
		return el.value;
	}
	async search(txt) {
		const $f = this.$b.find(".hkl-found").empty();
		if ((txt || "").trim().length < 2) return;
		const rows = await frappe.xcall("happy_kitchen.recipe_management.kitchen.find_items", { txt, limit: 12 });
		rows.forEach((r) => $(`<button class="hkl-tile">${esc(r.item_name)}<small>${esc(r.name)}</small></button>`)
			.on("click", () => { this.item = r; this.$b.find(".hkl-q").val(r.item_name); $f.empty(); this.preview(); }).appendTo($f));
	}
	async preview() {
		const $p = this.$b.find(".hkl-prev");
		try {
			const r = await frappe.xcall(API + "preview", { template: this.tpl.name, values: JSON.stringify(this.values), item: this.item ? this.item.name : null });
			$p.html(`<img src="data:image/png;base64,${r.png}" alt="">`);
		} catch (e) { $p.html(`<span class="hkl-muted">${__("Preview not available")}</span>`); }
	}
	async print() {
		const $m = this.$b.find(".hkl-msg");
		if (this.tpl.uses_item && !this.item) { $m.text(__("Pick a product first.")); return; }
		const $go = this.$b.find(".hkl-go").prop("disabled", true);
		try {
			const r = await frappe.xcall(API + "print_label", { template: this.tpl.name, values: JSON.stringify(this.values), item: this.item ? this.item.name : null, copies: this.copies });
			$m.text(__("Sent to the printer…"));
			this.watch(r.job, 0);
		} catch (e) { $m.text(__("Could not print. Try again.")); }
		$go.prop("disabled", false);
	}
	// Android's print screen (e.g. the Zebra Print app): one page per copy, at the label's size. No print server.
	async printHere() {
		const $m = this.$b.find(".hkl-msg");
		if (this.tpl.uses_item && !this.item) { $m.text(__("Pick a product first.")); return; }
		let r;
		try {
			r = await frappe.xcall(API + "preview", { template: this.tpl.name, values: JSON.stringify(this.values), item: this.item ? this.item.name : null });
		} catch (e) { $m.text(__("Could not print. Try again.")); return; }
		const w = Number(r.width_mm), h = Number(r.height_mm);
		$("#hkl-print, #hkl-print-css").remove();
		$(`<style id="hkl-print-css">#hkl-print { display: none; }
		@media print {
			@page { size: ${w}mm ${h}mm; margin: 0; }
			html, body { margin: 0 !important; padding: 0 !important; height: auto !important; min-height: 0 !important; }
			body > *:not(#hkl-print) { display: none !important; }
			#hkl-print { display: block; }
			#hkl-print img { display: block; width: ${w}mm; height: ${h - 0.5}mm; object-fit: contain; break-after: page; }
			#hkl-print img:last-child { break-after: auto; }
		}</style>`).appendTo("head");
		const $p = $(`<div id="hkl-print">${`<img src="data:image/png;base64,${r.png}" alt="">`.repeat(this.copies)}</div>`).appendTo("body");
		await Promise.all($p.find("img").get().map((i) => i.decode()));
		window.print();
	}
	async watch(job, n) {
		const $m = this.$b.find(".hkl-msg");
		const s = await frappe.xcall(API + "job_state", { job });
		if (s.status === "Printed") { $m.css("color", "var(--green-600)").text(__("Printed ✓")); return; }
		if (s.status === "Failed") { $m.css("color", "var(--red-600)").text(__("Failed: {0}", [s.error || ""])); return; }
		if (n < 40) setTimeout(() => this.watch(job, n + 1), 1500);
		else $m.text(__("Still waiting for the printer. Check that it is on."));
	}
}
})();
