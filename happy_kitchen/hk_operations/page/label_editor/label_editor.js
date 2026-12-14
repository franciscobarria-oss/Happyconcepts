// Copyright (c) 2026, Happy Kitchen and contributors
// Label Editor (managers): drag text, lines, boxes and barcodes on a label drawn at true size.
// "Check print picture" shows exactly what the printer gets (drawn on the server).
(() => {
const API = "happy_kitchen.hk_operations.label_custom.";
const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
const PRESETS = { "100 × 150 mm": [100, 150], "150 × 100 mm": [150, 100], "75 × 40 mm": [75, 40], "50 × 30 mm": [50, 30], "30 × 50 mm": [30, 50] };
const ITEM_FIELDS = [["item_name", "Product name"], ["item_name_zh", "Chinese name"], ["item_code", "Item code"], ["ingredients", "Ingredients"], ["allergens", "Allergens sentence"], ["net_weight", "Net weight"], ["storage", "Storage"], ["note", "Note line"]];
const BARCODES = ["CODE-128", "CODE-39", "EAN-13"];
const snap = (v) => Math.round(v * 2) / 2;

function css() {
	if (document.getElementById("hke-css")) return;
	$(`<style id="hke-css">
	.hke { display: flex; gap: 16px; align-items: flex-start; flex-wrap: wrap; }
	.hke-side { width: 290px; }
	.hke-card { border: 1px solid var(--border-color); border-radius: 10px; padding: 12px; background: var(--card-bg); margin-bottom: 12px; }
	.hke-card label { display: block; font-size: 12px; color: var(--text-muted); margin: 8px 0 2px; }
	.hke-card input, .hke-card select, .hke-card textarea { width: 100%; }
	.hke-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
	.hke-stage { overflow: auto; max-width: 100%; padding: 12px; background: var(--gray-200, #e5e5e5); border-radius: 10px; }
	.hke-label { position: relative; background: #fff; box-shadow: 0 1px 6px rgba(0,0,0,.3); }
	.hke-el { position: absolute; box-sizing: border-box; overflow: hidden; cursor: move; outline: 1px dashed #bbb; line-height: 1.18; color: #000; user-select: none; touch-action: none; }
	.hke-el.sel { outline: 2px solid var(--primary); z-index: 5; }
	.hke-el .h { position: absolute; right: 0; bottom: 0; width: 12px; height: 12px; background: var(--primary); cursor: nwse-resize; display: none; }
	.hke-el.sel .h { display: block; }
	.hke-el.line { background: #000; outline: none; }
	.hke-el.box { border: 2px solid #000; outline: none; }
	.hke-el.barcode { background: repeating-linear-gradient(90deg, #000 0 2px, #fff 2px 4px); opacity: .75; }
	.hke-pic { max-width: 100%; border: 1px solid var(--border-color); background: #fff; }
	</style>`).appendTo("head");
}

frappe.pages["label-editor"].on_page_load = function (wrapper) {
	frappe.ui.make_app_page({ parent: wrapper, title: __("Label Editor"), single_column: true });
	css();
	wrapper.hke = new Editor(wrapper);
};
frappe.pages["label-editor"].on_page_show = (wrapper) => wrapper.hke.show();

class Editor {
	constructor(wrapper) {
		this.page = wrapper.page;
		this.$b = $(wrapper).find(".layout-main-section");
		this.scale = 4;  // screen px per mm
		this.layout = { width_mm: 100, height_mm: 150, inputs: [], elements: [] };
		this.meta = { name: "", enabled: 1, uses_item: 0, printer: "" };
		this.sample = {};
		this.sel = null;
		this.page.set_primary_action(__("Save"), () => this.save());
		this.page.add_inner_button(__("New"), () => this.reset());
		this.page.add_inner_button(__("Open"), () => this.open());
		this.page.add_inner_button(__("Print"), () => this.print());
		this.page.add_inner_button(__("Check print picture"), () => this.check());
		this.page.add_inner_button(__("Delete"), () => this.remove());
		this.$b.html(`<div class="hke"><div class="hke-side"></div><div class="hke-stage"><div class="hke-label"></div></div></div><div class="hke-out" style="margin-top:12px"></div>`);
		this.$label = this.$b.find(".hke-label");
		this.$side = this.$b.find(".hke-side");
		this.$label.on("pointerdown", (e) => { if (e.target === this.$label[0]) this.select(null); });
		$(document).on("keydown.hke", (e) => {
			if (!this.sel || !$(this.$b).is(":visible") || $(e.target).is("input,textarea,select")) return;
			if (e.key === "Delete" || e.key === "Backspace") { this.layout.elements = this.layout.elements.filter((x) => x !== this.sel); this.select(null); this.draw(); }
		});
	}
	async show() {
		this.sample = await frappe.xcall(API + "sample_values");
		this.draw(); this.panel();
	}
	reset() { this.layout = { width_mm: 100, height_mm: 150, inputs: [], elements: [] }; this.meta = { name: "", enabled: 1, uses_item: 0, printer: "" }; this.select(null); this.draw(); this.panel(); }
	async open() {
		const rows = await frappe.xcall(API + "editor_templates");
		if (!rows.length) return frappe.msgprint(__("No templates yet."));
		frappe.prompt([{ fieldname: "t", fieldtype: "Select", label: __("Template"), options: rows.map((r) => r.name).join("\n"), reqd: 1 }], async (v) => {
			const d = await frappe.xcall(API + "load_template", { template: v.t });
			this.layout = d.layout; this.meta = { name: d.name, enabled: d.enabled, uses_item: d.uses_item, printer: d.printer || "" };
			this.select(null); this.draw(); this.panel();
		}, __("Open template"));
	}
	async save() {
		const m = this.meta;
		if (!m.name.trim()) return frappe.msgprint(__("Give the template a name."));
		this.syncInputs();
		await frappe.xcall(API + "save_template", { template: m.name.trim(), layout: JSON.stringify(this.layout), enabled: m.enabled ? 1 : 0, uses_item: m.uses_item ? 1 : 0, printer: m.printer || "" });
		frappe.show_alert({ message: __("Saved"), indicator: "green" });
		return true;
	}
	async print() {  // printing itself (product, copies) stays on the Print Labels page
		if (!(await this.save())) return;
		if (!this.meta.enabled) return frappe.msgprint(__("This template is switched off."));
		frappe.route_options = { template: this.meta.name.trim() };
		frappe.set_route("kitchen-labels");
	}
	async remove() {
		if (!this.meta.name) return;
		frappe.confirm(__("Delete the template {0}?", [this.meta.name]), async () => { await frappe.xcall(API + "delete_template", { template: this.meta.name }); this.reset(); });
	}
	async check() {
		this.syncInputs();
		const r = await frappe.xcall(API + "render_layout", { layout: JSON.stringify(this.layout), values: JSON.stringify(this.sample) });
		this.$b.find(".hke-out").html(`<h5>${__("What the printer gets")}</h5><img class="hke-pic" src="data:image/png;base64,${r.png}" alt="">`);
	}
	syncInputs() {  // typed placeholders become inputs on the tablet; keep any labels / kinds already given
		const have = Object.fromEntries(this.layout.inputs.map((i) => [i.key, i]));
		const keys = [];
		this.layout.elements.forEach((e) => { if (e.type === "text") (e.text.match(/\{([a-z0-9_]+)\}/g) || []).forEach((k) => keys.push(k.slice(1, -1))); });
		this.layout.inputs = [...new Set(keys)].filter((k) => !ITEM_FIELDS.some((f) => f[0] === k)).map((k) => have[k] || { key: k, label: k.replace(/_/g, " "), kind: /_on$|_date$|^best_before$|^use_by$/.test(k) ? "date" : "text", default: "" });
	}
	fill(t) { return (t || "").replace(/\{([a-z0-9_]+)\}/g, (m, k) => this.sample[k] || ""); }
	draw() {
		const L = this.layout, s = this.scale;
		this.$label.css({ width: L.width_mm * s, height: L.height_mm * s }).empty();
		L.elements.forEach((e) => {
			const $e = $(`<div class="hke-el ${e.type}${e === this.sel ? " sel" : ""}"><span class="t"></span><i class="h"></i></div>`)
				.css({ left: e.x * s, top: e.y * s, width: e.w * s, height: e.h * s });
			if (e.type === "text") $e.find(".t").text(this.fill(e.text)).css({ fontSize: e.size_mm * s, fontWeight: e.bold ? 700 : 400, textAlign: e.align, display: "block", whiteSpace: "pre-wrap" });
			if (e.type === "line") $e.css(e.w >= e.h ? { height: Math.max(1, (e.thickness_mm || 0.4) * s) } : { width: Math.max(1, (e.thickness_mm || 0.4) * s) });
			$e.on("pointerdown", (ev) => this.drag(ev, e, $e));
			this.$label.append($e);
		});
	}
	drag(ev, e, $e) {
		ev.stopPropagation(); ev.preventDefault();
		const resize = $(ev.target).hasClass("h");
		const sx = ev.clientX, sy = ev.clientY, o = { x: e.x, y: e.y, w: e.w, h: e.h }, s = this.scale;
		const first = this.sel !== e;
		this.sel = e; this.$label.find(".hke-el").removeClass("sel"); $e.addClass("sel");
		const move = (m) => {
			const dx = (m.clientX - sx) / s, dy = (m.clientY - sy) / s;
			if (resize) { e.w = Math.max(1, snap(o.w + dx)); e.h = Math.max(1, snap(o.h + dy)); }
			else { e.x = Math.max(0, snap(o.x + dx)); e.y = Math.max(0, snap(o.y + dy)); }
			$e.css({ left: e.x * s, top: e.y * s, width: e.w * s, height: e.h * s });
		};
		const up = () => { $(document).off("pointermove.hke", move).off("pointerup.hke", up); this.draw(); this.panel(); };
		$(document).on("pointermove.hke", move).on("pointerup.hke", up);
		if (first) this.panel();
	}
	select(e) { this.sel = e; this.draw(); this.panel(); }
	add(type) {
		const L = this.layout, n = { id: "e" + Date.now().toString(36), type, x: 5, y: 5, w: Math.min(60, L.width_mm - 10), h: 10 };
		if (type === "text") Object.assign(n, { text: "{item_name}", size_mm: 5, bold: false, align: "left" });
		if (type === "line") Object.assign(n, { h: 0.4, thickness_mm: 0.4 });
		if (type === "box") Object.assign(n, { h: 20, thickness_mm: 0.4 });
		if (type === "barcode") Object.assign(n, { h: 14, value: "{item_code}", kind: "CODE-128" });
		L.elements.push(n); this.select(n);
	}
	panel() {
		const m = this.meta, L = this.layout, e = this.sel;
		const preset = Object.entries(PRESETS).find(([, v]) => v[0] === L.width_mm && v[1] === L.height_mm);
		const num = (k, v, step = 0.5) => `<div><label>${k}</label><input type="number" step="${step}" data-p="${k}" value="${v}"></div>`;
		let html = `<div class="hke-card">
			<label>${__("Template name")}</label><input data-m="name" value="${esc(m.name)}">
			<label>${__("Label size")}</label><select data-m="preset">${Object.keys(PRESETS).map((k) => `<option ${preset && preset[0] === k ? "selected" : ""}>${k}</option>`).join("")}<option ${preset ? "" : "selected"}>${__("Custom")}</option></select>
			<div class="hke-grid">${num("Width mm", L.width_mm)}${num("Height mm", L.height_mm)}</div>
			<label><input type="checkbox" data-m="uses_item" ${m.uses_item ? "checked" : ""} style="width:auto"> ${__("Tablet asks for a product")}</label>
			<label><input type="checkbox" data-m="enabled" ${m.enabled ? "checked" : ""} style="width:auto"> ${__("Enabled")}</label></div>
			<div class="hke-card"><button class="btn btn-xs btn-default" data-add="text">${__("+ Text")}</button>
			<button class="btn btn-xs btn-default" data-add="line">${__("+ Line")}</button>
			<button class="btn btn-xs btn-default" data-add="box">${__("+ Box")}</button>
			<button class="btn btn-xs btn-default" data-add="barcode">${__("+ Barcode")}</button></div>`;
		if (e) {
			html += `<div class="hke-card"><b>${__(e.type)}</b>
			${e.type === "text" ? `<label>${__("Text (use {fields})")}</label><textarea data-e="text" rows="3">${esc(e.text)}</textarea>
				<label>${__("Insert field")}</label><select data-ins><option value="">—</option>${ITEM_FIELDS.map((f) => `<option value="${f[0]}">${f[1]}</option>`).join("")}<option value="@">${__("Typed on the tablet…")}</option></select>
				<div class="hke-grid"><div><label>${__("Size mm")}</label><input type="number" step="0.5" data-e="size_mm" value="${e.size_mm}"></div>
				<div><label>${__("Align")}</label><select data-e="align">${["left", "center", "right"].map((a) => `<option ${e.align === a ? "selected" : ""}>${a}</option>`).join("")}</select></div></div>
				<label><input type="checkbox" data-e="bold" ${e.bold ? "checked" : ""} style="width:auto"> ${__("Bold")}</label>` : ""}
			${e.type === "barcode" ? `<label>${__("Value")}</label><input data-e="value" value="${esc(e.value)}"><label>${__("Type")}</label><select data-e="kind">${BARCODES.map((b) => `<option ${e.kind === b ? "selected" : ""}>${b}</option>`).join("")}</select>` : ""}
			<div class="hke-grid">${["x", "y", "w", "h"].map((k) => `<div><label>${k} mm</label><input type="number" step="0.5" data-e="${k}" value="${e[k]}"></div>`).join("")}</div>
			<div style="margin-top:8px"><button class="btn btn-xs btn-default" data-dup>${__("Duplicate")}</button> <button class="btn btn-xs btn-danger" data-del>${__("Remove")}</button></div></div>`;
		}
		this.$side.html(html);
		const $s = this.$side;
		$s.find("[data-add]").on("click", (ev) => this.add(ev.currentTarget.dataset.add));
		$s.find("[data-m]").on("change", (ev) => {
			const k = ev.target.dataset.m, v = ev.target.type === "checkbox" ? (ev.target.checked ? 1 : 0) : ev.target.value;
			if (k === "preset") { const p = PRESETS[v]; if (p) { L.width_mm = p[0]; L.height_mm = p[1]; } this.draw(); this.panel(); } else m[k] = v;
		});
		$s.find("[data-p]").on("change", (ev) => { L[ev.target.dataset.p.startsWith("Width") ? "width_mm" : "height_mm"] = Math.max(10, Number(ev.target.value) || 10); this.draw(); this.panel(); });
		$s.find("[data-e]").on("change", (ev) => {
			const k = ev.target.dataset.e;
			e[k] = ev.target.type === "checkbox" ? ev.target.checked : ["text", "value", "align", "kind"].includes(k) ? ev.target.value : Number(ev.target.value);
			this.draw();
		});
		$s.find("[data-ins]").on("change", (ev) => {
			let k = ev.target.value; if (!k) return;
			const add = (key) => { e.text = (e.text ? e.text + " " : "") + "{" + key + "}"; this.draw(); this.panel(); };
			if (k === "@") frappe.prompt([{ fieldname: "k", fieldtype: "Data", label: __("Field name (letters, no spaces), e.g. made_on, best_before, weight"), reqd: 1 }], (v) => add(v.k.toLowerCase().replace(/[^a-z0-9_]/g, "")), __("Typed field"));
			else add(k);
		});
		$s.find("[data-dup]").on("click", () => { const c = { ...e, id: "e" + Date.now().toString(36), x: e.x + 3, y: e.y + 3 }; this.layout.elements.push(c); this.select(c); });
		$s.find("[data-del]").on("click", () => { this.layout.elements = this.layout.elements.filter((x) => x !== e); this.select(null); });
	}
}
})();
