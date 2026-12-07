"""Sample Request: pure rules (no frappe), unit-tested in tests/test_sample_request_rules.py.

A Sample Request is one customer ask for samples: stages Requested -> Confirmed -> Made internally ->
Sent -> Feedback received -> Converted / Declined / Resend. Cost is product only (packaging is information).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

STATUSES = ["Requested", "Confirmed", "Made internally", "Sent", "Feedback received", "Converted", "Declined", "Resend"]
# the blocks of the old Samples sheet
BLOCKS = [
	("Sent", "SENT SAMPLES", ["Sent", "Feedback received", "Converted", "Declined", "Resend"]),
	("Confirmed", "CONFIRMED SAMPLES", ["Confirmed", "Made internally"]),
	("Requested", "SAMPLES REQUESTED - WAITING FOR MORE INFO", ["Requested"]),
]
CLOSED = {"Converted", "Declined"}
PACKAGING_TYPES = ["", "Loose", "Individual bag", "Bag of N", "Box", "Tin", "Cake board / tray", "Other"]
STEP_INTERNAL = "1st round internal"
STEP_SEND = "Send to customer"
STEP_INTERNAL_ONLY = "Internal sample"


def d(v):
	if isinstance(v, datetime):
		return v.date()
	if isinstance(v, date):
		return v
	if not v:
		return None
	return date.fromisoformat(str(v)[:10])


def num(v) -> float:
	try:
		return float(v or 0)
	except (TypeError, ValueError):
		return 0.0


def line_cost(qty, unit_cost) -> float:
	return round(num(qty) * num(unit_cost), 4)


def total_cost(lines: list[dict]) -> float:
	return round(sum(line_cost(l.get("qty"), l.get("unit_cost")) for l in lines), 4)


def default_follow_up(sent_on, days: int = 7):
	s = d(sent_on)
	return s + timedelta(days=int(days)) if s else None


def block_of(status: str) -> str:
	for key, _title, members in BLOCKS:
		if status in members:
			return key
	return "Requested"


def is_converted(sample_date, orders: list[dict], window_days: int = 30) -> dict | None:
	"""First real order after the sample, within the window. orders: {name, date, total, is_sample}.
	An order on the sample day itself counts as after it. Sample orders and zero totals never count."""
	start = d(sample_date)
	if not start:
		return None
	end = start + timedelta(days=int(window_days))
	best = None
	for o in orders:
		od = d(o.get("date"))
		if not od or od < start or od > end or o.get("is_sample") or num(o.get("total")) <= 0:
			continue
		if best is None or (od, str(o.get("name"))) < (d(best["date"]), str(best["name"])):
			best = o
	return best


def status_for(current: str, converted: bool) -> str:
	"""Automatic move only: a sent sample whose customer ordered becomes Converted. Never downgrades."""
	if converted and current in ("Sent", "Feedback received", "Resend"):
		return "Converted"
	return current


def is_overdue(status: str, follow_up_on, today) -> bool:
	f, t = d(follow_up_on), d(today)
	return bool(f and t and f < t and status in ("Sent", "Resend"))


def day_steps(req: dict, day) -> list[str]:
	"""What is due for this request on this day, as on the weekday grid of the old sheet."""
	dd = d(day)
	steps = []
	if d(req.get("make_on")) == dd and req.get("status") in ("Confirmed", "Made internally", "Requested"):
		steps.append(STEP_INTERNAL)
	if d(req.get("sample_date")) == dd:
		steps.append(STEP_INTERNAL_ONLY if req.get("internal_only") else STEP_SEND)
	return steps


def relevant_on(req: dict, days: list) -> bool:
	"""A request shows on the sheet when something is due on a chosen day."""
	return any(day_steps(req, x) for x in days)


def parse_days(frm=None, to=None, dates: str | None = None, week_of=None) -> list[date]:
	"""Days to print: an explicit comma list, a from-to range (max 31 days), or the Monday-Sunday week of a date."""
	if dates:
		out = sorted({d(x.strip()) for x in dates.split(",") if x.strip()})
		return [x for x in out if x][:31]
	if week_of:
		w = d(week_of)
		monday = w - timedelta(days=w.weekday())
		return [monday + timedelta(days=i) for i in range(7)]
	a, b = d(frm), d(to or frm)
	if not a:
		return []
	if b < a:
		a, b = b, a
	return [a + timedelta(days=i) for i in range(min((b - a).days + 1, 31))]


def product_line(l: dict) -> str:
	"""Plain-words line for one product: '2 x Small stars (butter), 12 g, 2 pcs per bag, individual bag'."""
	name = (l.get("product_name") or l.get("item_name") or l.get("item") or "").strip()
	q = num(l.get("qty"))
	bits = [f"{q:g} x {name}" if q else name]
	if l.get("flavour"):
		bits[0] += f" ({l['flavour']})"
	if num(l.get("weight_g")):
		bits.append(f"{num(l['weight_g']):g} g")
	if l.get("size_note"):
		bits.append(l["size_note"])
	pk = packaging_text(l)
	if pk:
		bits.append(pk)
	if l.get("recipe_of"):
		bits.append(f"use recipe of {l['recipe_of']}")
	return ", ".join(bits)


def packaging_text(l: dict) -> str:
	t = l.get("packaging_type") or ""
	if not t and not l.get("packaging_note") and not l.get("tray_size"):
		return ""
	bits = []
	per = int(num(l.get("pieces_per_pack")))
	if per:
		bits.append(f"{per} pcs per pack")
	packs = int(num(l.get("pack_count")))
	if packs:
		bits.append(f"{packs} packs")
	if t:
		bits.append(t.lower())
	if l.get("tray_size"):
		bits.append(l["tray_size"])
	if l.get("label_needed"):
		bits.append("label")
	if l.get("packaging_note"):
		bits.append(l["packaging_note"])
	return ", ".join(bits)


def group_blocks(requests: list[dict]) -> list[dict]:
	"""Requests under the three sheet blocks, each oldest request first."""
	out = []
	for key, title, _m in BLOCKS:
		rows = [r for r in requests if block_of(r.get("status") or "Requested") == key]
		rows.sort(key=lambda r: (str(r.get("requested_on") or ""), str(r.get("name") or "")))
		if rows:
			out.append({"key": key, "title": title, "rows": rows})
	return out


def conversion_summary(rows: list[dict]) -> dict:
	"""rows: {status, total_cost, first_order_value}. Converted % is of requests that were sent."""
	sent = [r for r in rows if r.get("status") in ("Sent", "Feedback received", "Converted", "Declined", "Resend")]
	conv = [r for r in sent if r.get("status") == "Converted"]
	cost = round(sum(num(r.get("total_cost")) for r in rows), 4)
	cost_sent = round(sum(num(r.get("total_cost")) for r in sent), 4)
	return {
		"requests": len(rows), "sent": len(sent), "converted": len(conv),
		"converted_pct": round(100.0 * len(conv) / len(sent), 1) if sent else 0.0,
		"cost": cost,
		"first_order_value": round(sum(num(r.get("first_order_value")) for r in conv), 2),
		"cost_per_converted": round(cost_sent / len(conv), 2) if conv else 0.0,
	}
