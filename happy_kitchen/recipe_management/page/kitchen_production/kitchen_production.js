// Copyright (c) 2026, Happy Kitchen and contributors
// Each kitchen screen keeps its helpers in its own scope, so several can load in one session.
(() => {
// Shared look for the kitchen screens (large touch targets; English or 繁體中文 via the EN / 中 toggle).
function hkk_css() {
	if (document.getElementById("hkk-css")) return;
	$(`<style id="hkk-css">
	.hkk { max-width: 1100px; margin: 0 auto; padding-bottom: 90px; }
	.hkk h4 { margin: 18px 0 10px; font-weight: 700; }
	.hkk-bar { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin: 6px 0 12px; }
	.hkk-input, .hkk-select { min-height: 52px; font-size: 18px; padding: 8px 14px; border-radius: 12px; border: 1px solid var(--border-color); background: var(--control-bg); }
	.hkk-input.hkk-num { width: 130px; text-align: right; font-size: 22px; }
	.hkk-search { flex: 1; min-width: 220px; }
	.hkk-chip { min-height: 44px; padding: 8px 16px; border-radius: 22px; border: 1px solid var(--border-color); background: var(--card-bg); font-size: 16px; }
	.hkk-chip.on { background: var(--primary); color: var(--hk-on-brand, #fff); border-color: var(--primary); }
	.hkk-tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 12px; }
	.hkk-tile { text-align: left; min-height: 96px; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--border-color); background: var(--card-bg); font-size: 16px; line-height: 1.3; }
	.hkk-tile b { display: block; font-size: 17px; }
	.hkk-tile small { color: var(--text-muted); }
	.hkk-tile.sel { outline: 3px solid var(--primary); }
	.hkk-card { border: 1px solid var(--border-color); border-radius: 14px; padding: 14px 16px; background: var(--card-bg); margin-bottom: 12px; }
	.hkk-row { display: grid; grid-template-columns: 1fr auto; gap: 10px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--border-color); font-size: 17px; }
	.hkk-row:last-child { border-bottom: 0; }
	.hkk-step { display: inline-flex; align-items: center; gap: 6px; }
	.hkk-step button { width: 52px; height: 52px; border-radius: 12px; font-size: 26px; border: 1px solid var(--border-color); background: var(--card-bg); }
	.hkk-big { width: 100%; min-height: 62px; font-size: 20px; border-radius: 14px; margin-top: 14px; }
	.hkk-table { width: 100%; font-size: 16px; } .hkk-table td, .hkk-table th { padding: 10px 8px; border-bottom: 1px solid var(--border-color); }
	.hkk-table th { font-weight: 600; color: var(--text-muted); font-size: 13px; }
	.hkk-r { text-align: right; white-space: nowrap; }
	.hkk-bad { color: var(--hk-danger, var(--red-600, #c53030)); font-weight: 700; } .hkk-ok { color: var(--hk-success, var(--green-600, #2f855a)); }
	.hkk-flag { display: inline-block; background: var(--hk-warning-soft, var(--orange-100, #feebc8)); color: var(--hk-warning, var(--orange-800, #9c4221)); border-radius: 10px; padding: 2px 10px; margin: 2px 4px 2px 0; font-size: 14px; }
	.hkk-banner { padding: 14px 16px; border-radius: 12px; margin: 10px 0; font-size: 16px; background: var(--bg-light-gray); }
	.hkk-banner.ok { background: var(--hk-success-soft, var(--green-50, #f0fff4)); border: 1px solid var(--hk-success-soft, var(--green-300, #9ae6b4)); }
	.hkk-banner.warn { background: var(--hk-warning-soft, var(--orange-50, #fffaf0)); border: 1px solid var(--hk-warning-soft, var(--orange-300, #fbd38d)); }
	.hkk-cols { display: grid; grid-template-columns: 1.6fr 1fr; gap: 18px; align-items: start; }
	.hkk-sticky { position: sticky; top: calc(var(--navbar-height, 48px) + 10px); }
	@media (max-width: 900px) { .hkk-cols { grid-template-columns: 1fr; } .hkk-sticky { position: static; } }
	</style>`).appendTo("head");
}
const hkk_esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
const hkk_num = (v, d = 2) => format_number(v || 0, null, d);
const hkk_cur = (v) => format_currency(v || 0, frappe.defaults.get_default("currency"), 2);
// Production screen: pick recipes, set batches, check ingredients, log it.
// Layout follows the Figma "Select a recipe" / "Submitted result" tablet frames (2026-12-21). The
// order handoff banner of the design is not shown: no reliable order-to-production link exists.
const HKK_API = "happy_kitchen.recipe_management.kitchen.";

function hkk_prod_css() {
	if (document.getElementById("hkk-prod-css")) return;
	$(`<style id="hkk-prod-css">
	.hkk-prod { color: #203047; max-width: 1024px; }
	.hkk-prod .hkk-eyebrow { font-size: 11px; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; color: #657080; }
	.hkk-prod .hkk-sub { color: #657080; font-size: 15px; }
	.hkk-prod .hkk-pcard { background: #fff; border: 1px solid #e5e6e8; border-radius: 14px; padding: 24px; margin-bottom: 16px; }
	.hkk-prod .hkk-pcard h4 { font-size: 22px; font-weight: 600; margin: 0 0 6px; }
	.hkk-prod .hkk-input, .hkk-prod .hkk-select { background: #f6f5f2; border: 1px solid #e5e6e8; border-radius: 8px; min-height: 48px; font-size: 16px; }
	.hkk-prod .hkk-chip { min-height: 48px; border-radius: 8px; border: 1px solid #e5e6e8; background: #fff; font-size: 16px; font-weight: 600; }
	.hkk-prod .hkk-chip.on { background: #f8ece6; color: #a43422; border-color: #f8ece6; }
	.hkk-prod .hkk-list-head, .hkk-prod .hkk-list-row { display: grid; grid-template-columns: minmax(0, 1fr) 160px 150px; gap: 12px; align-items: center; padding: 12px; }
	.hkk-prod .hkk-list-head { background: #f6f5f2; border-radius: 6px; color: #657080; font-size: 11px; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; padding: 8px 12px; }
	.hkk-prod .hkk-list-row { border-bottom: 1px solid #e5e6e8; min-height: 72px; }
	.hkk-prod .hkk-list-row:last-child { border-bottom: 0; }
	.hkk-prod .hkk-list-row b { font-size: 16px; } .hkk-prod .hkk-list-row small { display: block; color: #657080; font-size: 13px; }
	.hkk-prod .hkk-pbtn { min-height: 48px; padding: 8px 18px; border: 1px solid #e5e6e8; border-radius: 8px; background: #fff; color: #203047; font-size: 15px; font-weight: 600; cursor: pointer; }
	.hkk-prod .hkk-pbtn.primary { background: #a43422; border-color: #a43422; color: #fff; }
	.hkk-prod .hkk-pbtn.on { background: #f8ece6; color: #a43422; border-color: #f8ece6; }
	.hkk-prod .hkk-pbtn:disabled { opacity: .5; cursor: default; }
	.hkk-prod .hkk-actions { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 12px; }
	.hkk-prod .hkk-key { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px 24px; margin-top: 12px; }
	.hkk-prod .hkk-key small { display: block; font-size: 11px; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; color: #657080; }
	.hkk-prod .hkk-key b { font-size: 20px; font-weight: 600; }
	.hkk-prod .hkk-saved { background: #e7f1ea; border-radius: 10px; padding: 15px 18px; margin-bottom: 16px; }
	.hkk-prod .hkk-saved small { display: block; font-size: 11px; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; color: #295c45; }
	.hkk-prod .hkk-saved b { display: block; font-size: 18px; margin: 4px 0; }
	.hkk-prod .hkk-pill { display: inline-flex; padding: 5px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; background: #f1f2f3; color: #657080; }
	.hkk-prod .hkk-pill.ok { background: #e7f1ea; color: #295c45; }
	.hkk-prod .hkk-cols { grid-template-columns: minmax(0, 1fr); }
	@media (min-width: 1100px) { .hkk-prod .hkk-cols { grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); } }
	</style>`).appendTo("head");
}

frappe.pages["kitchen-production"].on_page_load = function (wrapper) {
	frappe.ui.make_app_page({ parent: wrapper, title: __("Production"), single_column: true });
	hkk_css();
	hkk_prod_css();
	wrapper.hkk = new HKKProduction(wrapper);
};
frappe.pages["kitchen-production"].on_page_show = (wrapper) => wrapper.hkk.load();

class HKKProduction {
	constructor(wrapper) {
		this.$b = $(wrapper).find(".layout-main-section");
		this.run = {}; // recipe -> batches
		this.type = "";
		this.q = "";
		this.busy = false; // one log at a time
	}
	async load() {
		this.recipes = await frappe.xcall(HKK_API + "production_recipes");
		this.render();
	}
	render() {
		const types = [["", __("All")], ["Finished Product", __("Finished")], ["Batch Preparation", __("Batch prep")], ["Recipe Component", __("Component")]];
		this.$b.html(`<div class="hkk hkk-prod">
			<div class="hkk-eyebrow">${__("Recipes & kitchen")}</div>
			<div class="hkk-sub" style="margin:4px 0 16px">${frappe.datetime.str_to_user(this.date || frappe.datetime.get_today())}</div>
			<div class="hkk-cols">
			<div>
				<div class="hkk-pcard">
					<h4>${__("Recipe finder")}</h4>
					<div class="hkk-sub" style="margin-bottom:12px">${__("Choose a recipe to add to the run.")}</div>
					<div class="hkk-bar">
						<input class="hkk-input hkk-search" type="search" aria-label="${__("Search by name or SKU")}" placeholder="${__("Search by name or SKU")}" value="${hkk_esc(this.q)}">
						<input class="hkk-input hkk-date" type="date" aria-label="${__("Production date")}" value="${this.date || frappe.datetime.get_today()}" style="width:180px">
					</div>
					<div class="hkk-bar">${types.map(([v, l]) => `<button class="hkk-chip ${this.type === v ? "on" : ""}" data-type="${v}">${l}</button>`).join("")}</div>
					<div class="hkk-list-head"><span>${__("Recipe")}</span><span>${__("Yield per batch")}</span><span>${__("Action")}</span></div>
					<div class="hkk-tiles"></div>
				</div>
			</div>
			<div class="hkk-sticky">
				<div class="hkk-pcard"><h4>${__("Today's run")}</h4><div class="hkk-run"></div></div>
				<div class="hkk-preview"></div>
			</div>
		</div></div>`);
		this.$b.find(".hkk-search").on("input", (e) => { this.q = e.target.value; this.render_tiles(); });
		this.$b.find(".hkk-date").on("change", (e) => { this.date = e.target.value; });
		this.$b.find(".hkk-chip").on("click", (e) => { this.type = $(e.currentTarget).data("type"); this.render(); });
		this.render_tiles();
		this.render_run();
	}
	render_tiles() {
		const q = this.q.trim().toLowerCase();
		const list = this.recipes.filter((r) => (!this.type || r.recipe_type === this.type) && (!q || `${r.recipe_name} ${r.name}`.toLowerCase().includes(q)));
		this.$b.find(".hkk-tiles").html(list.map((r) => `<div class="hkk-list-row">
			<span><b>${hkk_esc(r.recipe_name)}</b><small>${hkk_esc(r.name)}</small></span>
			<span>${hkk_num(r.batch_yield, 0)} ${hkk_esc(r.yield_uom || "")}</span>
			<span><button class="hkk-pbtn hkk-add ${this.run[r.name] ? "on" : ""}" data-r="${hkk_esc(r.name)}">${this.run[r.name] ? __("Added") : __("Add recipe")}</button></span></div>`).join("")
			|| `<p class="text-muted" style="padding:12px">${__("No recipes found")}</p>`);
		this.$b.find(".hkk-add").on("click", (e) => {
			const r = $(e.currentTarget).data("r");
			this.run[r] = this.run[r] ? this.run[r] : 1;
			this.render_tiles(); this.render_run();
		});
	}
	render_run() {
		const names = Object.keys(this.run);
		const by = Object.fromEntries(this.recipes.map((r) => [r.name, r]));
		const $run = this.$b.find(".hkk-run");
		if (!names.length) {
			$run.html(`<div class="hkk-sub"><b style="display:block;color:#203047">${__("No recipes added yet")}</b>${__("Add a recipe to enter batches and review ingredient needs.")}</div>`);
			this.$b.find(".hkk-preview").empty();
			return;
		}
		$run.html(names.map((n) => `<div class="hkk-row" data-r="${hkk_esc(n)}">
			<div><b>${hkk_esc(by[n].recipe_name)}</b><br><small class="text-muted">= ${hkk_num(this.run[n] * by[n].batch_yield, 0)} ${hkk_esc(by[n].yield_uom || "")}</small></div>
			<div class="hkk-step"><button data-d="-1" aria-label="${__("Fewer batches")}">−</button><input class="hkk-input hkk-num" type="number" inputmode="decimal" step="any" min="0" aria-label="${__("Batches")}" value="${this.run[n]}" style="width:90px"><button data-d="1" aria-label="${__("More batches")}">+</button></div>
		</div>`).join("") + `
			<p class="hkk-sub" style="margin-top:10px">${__("Logging the run creates a production record. Stock entries follow the settings. Batch labels are optional afterwards.")}</p>
			<div class="hkk-actions"><button class="hkk-pbtn hkk-check">${__("Check ingredients")}</button>
			<button class="hkk-pbtn primary hkk-log">${__("Log production")}</button></div>`);
		$run.find(".hkk-step button").on("click", (e) => {
			const n = $(e.currentTarget).closest(".hkk-row").data("r");
			this.run[n] = Math.max(0, (Number(this.run[n]) || 0) + Number($(e.currentTarget).data("d")));
			if (!this.run[n]) delete this.run[n];
			this.render_tiles(); this.render_run();
		});
		$run.find(".hkk-num").on("change", (e) => {
			const n = $(e.currentTarget).closest(".hkk-row").data("r");
			const v = Number(e.target.value);
			if (v > 0) this.run[n] = v; else delete this.run[n];
			this.render_tiles(); this.render_run();
		});
		$run.find(".hkk-check").on("click", () => this.preview());
		$run.find(".hkk-log").on("click", () => this.log());
	}
	entries() {
		return Object.entries(this.run).map(([recipe, batches]) => ({ recipe, batches }));
	}
	async preview() {
		const p = await frappe.xcall(HKK_API + "production_preview", { entries: this.entries() });
		this.$b.find(".hkk-preview").html(`<div class="hkk-pcard">
			<h4>${__("Ingredients needed")}</h4>
			${p.short_count ? `<div class="hkk-banner warn">${__("{0} ingredient(s) short in stock", [p.short_count])}</div>` : `<div class="hkk-banner ok">${__("Everything is in stock")}</div>`}
			<table class="hkk-table"><tr><th>${__("Ingredient")}</th><th class="hkk-r">${__("Need")}</th><th class="hkk-r">${__("In stock")}</th></tr>
			${p.lines.map((l) => `<tr><td>${hkk_esc(l.item_name)}</td><td class="hkk-r">${hkk_num(l.needed)} ${hkk_esc(l.stock_uom)}</td>
				<td class="hkk-r ${l.short > 0 ? "hkk-bad" : "hkk-ok"}">${hkk_num(l.in_stock)}</td></tr>`).join("")}</table>
			<p class="text-muted" style="margin-top:8px">${__("Ingredient cost")}: <b>${hkk_cur(p.total_cost)}</b></p></div>`);
	}
	log() {
		if (this.busy) return;
		const n = Object.keys(this.run).length;
		frappe.confirm(__("Log {0} recipe(s) as produced on {1}?", [n, frappe.datetime.str_to_user(this.date || frappe.datetime.get_today())]), async () => {
			if (this.busy) return;
			this.busy = true;
			this.$b.find(".hkk-log").prop("disabled", true);
			let r;
			try {
				r = await frappe.xcall(HKK_API + "log_production", { entries: this.entries(), posting_date: this.date || frappe.datetime.get_today() });
			} catch (e) {
				// The run may or may not have been saved (a dropped connection): never imply either, and
				// do not resend blindly, because that could log it twice.
				this.busy = false;
				this.$b.find(".hkk-log").prop("disabled", false);
				frappe.msgprint({ title: __("Not confirmed"), indicator: "orange",
					message: __("The run was not confirmed as saved. Check the {0} before logging it again.", [`<a href="/app/recipe-production-log">${__("Recipe Production Logs")}</a>`]) });
				return;
			}
			this.busy = false;
			this.run = {};
			this.result(r.name);
		});
	}
	async result(name) {
		// Everything shown here is read back from the saved log, not from what was typed.
		const d = await frappe.xcall(HKK_API + "production_result", { name });
		const first = d.items[0] || {};
		const made = d.items.map((i) => `${hkk_num(i.units, 0)} ${hkk_esc(i.uom || "")}`).join(" + ");
		const draft = d.stock_entries.some((e) => e.status === "Draft");
		this.$b.html(`<div class="hkk hkk-prod">
			<div class="hkk-eyebrow">${__("Recipes & kitchen")}</div>
			<h3 style="margin:4px 0">${__("Production log {0}", [hkk_esc(d.name)])}</h3>
			<div class="hkk-sub">${frappe.datetime.str_to_user(d.posting_date)}</div>
			<div class="hkk-saved" style="margin-top:16px"><small>${__("Saved")}</small><b>${d.docstatus === 1 ? __("Production log submitted") : __("Production log saved")}</b>
				<div>${d.stock_entries.length ? (draft ? __("{0} is submitted. The stock entry below is still a draft and has not posted stock.", [hkk_esc(d.name)]) : __("{0} is submitted.", [hkk_esc(d.name)])) : __("{0} is submitted. No stock entry was made.", [hkk_esc(d.name)])}</div></div>
			<div class="hkk-pcard"><h4>${__("Run details")}</h4>
				${d.items.map((i) => `<div class="hkk-sub">${hkk_esc(i.recipe_name)} · ${hkk_esc(i.recipe)}</div>
				<div class="hkk-key"><div><small>${__("Batches")}</small><b>${hkk_num(i.batches, 0)}</b></div><div><small>${__("Made")}</small><b>${hkk_num(i.units, 0)} ${hkk_esc(i.uom || "")}</b></div>
				<div><small>${__("Production date")}</small><b>${frappe.datetime.str_to_user(d.posting_date)}</b></div>
				<div><small>${__("Lot")}</small><b>${hkk_esc(i.lot_no || "-")}</b></div><div><small>${__("Use by")}</small><b>${i.use_by ? frappe.datetime.str_to_user(i.use_by) : "-"}</b></div>
				<div><small>${__("Warehouse")}</small><b>${hkk_esc(d.warehouse || "-")}</b></div></div>`).join("<hr>")}</div>
			${d.stock_entries.length ? `<div class="hkk-pcard"><h4>${__("Stock entries")}</h4>
				<table class="hkk-table"><tr><th>${__("Reference")}</th><th>${__("Type")}</th><th>${__("Status")}</th></tr>
				${d.stock_entries.map((e) => `<tr><td><a href="/app/stock-entry/${hkk_esc(e.name)}">${hkk_esc(e.name)}</a></td><td>${hkk_esc(e.type)}</td><td><span class="hkk-pill ${e.status === "Submitted" ? "ok" : ""}">${hkk_esc(__(e.status))}</span></td></tr>`).join("")}</table></div>` : ""}
			<div class="hkk-pcard"><h4>${__("Next actions")}</h4><div class="hkk-sub">${__("Print labels only if you need them.")}</div>
				<div class="hkk-actions"><button class="hkk-pbtn primary hkk-back">${__("Back to production")}</button>
				<button class="hkk-pbtn hkk-labels">${__("Print batch labels")}</button></div></div></div>`);
		this.$b.find(".hkk-back").on("click", () => this.load());
		// printing stays optional: it only opens the existing log, where "Print batch labels" lives
		this.$b.find(".hkk-labels").on("click", () => frappe.set_route("Form", "Recipe Production Log", d.name));
	}
}
})();
