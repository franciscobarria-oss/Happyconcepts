"""Pure rules for picking orders out of e-mail (no Frappe import; tests/test_email_orders.py).

gmail_orders.py feeds these a Gmail API message and acts on the result. Nothing here guesses:
a line that is not clearly "<code> | <name> | <qty>" or "<qty> x <name>" / "<name> x <qty>"
goes to `unparsed` for a person to read."""

from __future__ import annotations

import base64
import html
import re
from email.utils import parseaddr

from happy_kitchen.hk_operations import order_prices

NUM = r"\d+(?:\.\d+)?"
QTY_FIRST = re.compile(rf"^(?P<qty>{NUM})\s*(?:[x×*]\s+|(?:pcs?|pieces?|boxes|box|kg|g)\s+(?:of\s+)?)(?P<rest>.+)$", re.I)
QTY_LAST = re.compile(rf"^(?P<rest>.+?)\s*(?:[x×*]\s*)(?P<qty>{NUM})\s*(?:pcs?|pieces?|boxes|box|kg|g)?$", re.I)
# Sodexo PO row: "1 CA05N4HA Black Sesame Roll 200.00 個 4.00 800.00" (line no., code, name, qty, unit, price, total)
AMT = r"\d[\d,]*(?:\.\d+)?"
UNIT_ROW = re.compile(rf"^\d{{1,3}}\s+(?P<code>[A-Za-z0-9][A-Za-z0-9._/-]{{2,31}})\s+(?P<name>.+?)\s+(?P<qty>{AMT})\s*"
                      rf"(?P<unit>個|个|件|盒|包|箱|pcs?|ea|each|kg|g|box)\s+(?P<price>{AMT})\s+(?P<total>{AMT})$", re.I)
CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{1,31}$")
HEADER_WORDS = {"qty", "quantity", "code", "sku", "item", "product", "description", "name"}
MAX_BODY = 20000
MAX_PDFS = 8
MAX_PDF_TEXT = 20000
MAX_CELL = 300


def header(payload: dict, name: str) -> str:
	for h in (payload or {}).get("headers") or []:
		if (h.get("name") or "").lower() == name.lower():
			return h.get("value") or ""
	return ""


def parse_sender(value: str) -> tuple[str, str]:
	"""'"Cafe A" <a@x.com>' -> ('Cafe A', 'a@x.com'). An unquoted comma in the name (Outlook and
	Google Groups write "Lau, Jackison <j@x.com>") stays part of the name."""
	m = re.match(r"^\s*(?P<name>.*?)\s*<(?P<addr>[^<>@\s]+@[^<>\s]+)>\s*$", value or "")
	if m:
		return m.group("name").strip().strip("'\"").strip(), m.group("addr").strip().lower()
	name, addr = parseaddr(value or "")
	return name.strip(), addr.strip().lower()


def sender_allowed(address: str, allowed: str | None) -> bool:
	"""`allowed` is a comma / space / line separated list of addresses or @domains; blank = everyone."""
	entries = [e.strip().lower() for e in re.split(r"[,\s;]+", allowed or "") if e.strip()]
	if not entries:
		return True
	address = (address or "").lower()
	return any(address == e or (e.startswith("@") and address.endswith(e)) for e in entries)


def is_reply(subject: str, payload: dict) -> bool:
	"""A reply, not a forward: the subject starts Re: / AW: / 回覆: / 回复:, or the mail carries In-Reply-To."""
	if re.match(r"\s*(re|aw|回覆|回复)\s*[:：]", subject or "", re.I):
		return True
	return bool(header(payload, "In-Reply-To").strip())


def skip_reply(address: str, subject: str, payload: dict, has_pdf: bool, skip_senders: str | None) -> bool:
	"""True for a plain reply (no PDF) from a sender on the skip list (addresses or domains; a domain also
	covers its sub-domains). Forwards and replies that carry a PDF are still read."""
	if has_pdf or not is_reply(subject, payload):
		return False
	address = (address or "").strip().lower()
	for e in re.split(r"[,\s;]+", skip_senders or ""):
		e = e.strip().lower()
		if not e:
			continue
		if "@" in e.lstrip("@"):
			if address == e:
				return True
		else:
			d = e.lstrip("@")
			if address.endswith("@" + d) or address.endswith("." + d):
				return True
	return False


def search_query(label: str, look_back_days, extra_senders: str | None = None) -> str:
	"""The Gmail search: mail under the label, plus anything from the extra senders (addresses or @domains,
	comma / space / line separated), from the last `look_back_days` days. An entry written `to:address` matches
	everything sent or delivered to that address (a shared orders@ mailbox); a blank label drops the label term."""
	label = (label or "").replace('"', "").strip()
	terms = [f'label:"{label}"'] if label else []
	seen = []
	for e in re.split(r"[,\s;]+", extra_senders or ""):
		e = e.strip().lower()
		to = e.startswith("to:")
		e = e[3:] if to else e
		e = e.lstrip("@")
		if not (e and ("." in e or "@" in e) and re.fullmatch(r"[a-z0-9._+\-]+(@[a-z0-9.\-]+)?", e)):
			continue
		if (to, e) in seen:
			continue
		seen.append((to, e))
		terms += [f"to:{e}", f"deliveredto:{e}"] if to else [f"from:{e}"]
	days = int(look_back_days or 14)
	if not terms:
		return f"newer_than:{days}d"
	if len(terms) == 1:
		return f"{terms[0]} newer_than:{days}d"
	return "(" + " OR ".join(terms) + f") newer_than:{days}d"


def review_reasons(status: str, lines: int, unparsed: int, has_sales_order: bool, pdfs: int, pdf_lines_found: bool,
                   prices: dict | None = None) -> list[str]:
	"""Plain sentences for a person looking at an Email Order: why it has this status and what to do.
	`prices` counts lines per order_prices status; price warnings never change the status."""
	out = []
	if status == "Draft order":
		out.append("Every line was read and a draft sales order was made. Check it against the PDF, then submit it.")
	elif status == "Revised":
		out.append("This email changed an earlier order. The draft sales order now shows the new lines.")
	elif status == "Ignored":
		out.append("Nothing to do: the sender is not allowed, nothing changed, or every PO already has an order.")
	elif status == "Order confirmed":
		out.append("Someone checked this order against the PDF and confirmed it.")
	elif status == "Done by hand":
		out.append("Someone entered this order by hand and closed the email.")
	elif status == "Failed":
		out.append("Reading the email failed (see the error below). Use Read again, or enter the order by hand.")
	elif status == "Needs review":
		if not lines:
			if pdfs and not pdf_lines_found:
				out.append("The PDF has no table or item lines this reader knows yet. Enter the order by hand from the PDF, then mark it entered by hand.")
			elif pdfs:
				out.append("Lines were found in the PDF but none could be turned into an order. Enter the order by hand.")
			else:
				out.append("No order lines were found in the email text and it has no PDF. Read it, then enter the order by hand if it is one.")
		if unparsed:
			out.append("{unparsed} line(s) could not be read (listed below). Add them to the draft order by hand.")
		if lines and has_sales_order:
			out.append("A draft sales order was made from the lines that could be read. Check it against the PDF.")
		if lines and not has_sales_order and not unparsed:
			out.append("The lines were read but the order is held back, usually because it follows an order already submitted. Check it by hand.")
	prices = prices or {}
	if status not in ("Ignored", "Done by hand"):
		if prices.get(order_prices.DIFFERS):
			out.append("{differs} line(s): the customer's PO price is not our price (highlighted). Our price is on the order; check which one is right.")
		if prices.get(order_prices.USED):
			out.append("{used} line(s) had no price of ours: the customer's PO price was put on the order.")
		if prices.get(order_prices.NONE):
			out.append("{none} line(s) have no price on the PO and none of ours: add the price on the order.")
	return out


def _b64(data: str) -> str:
	if not data:
		return ""
	return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace")


def _strip_html(text: str) -> str:
	text = re.sub(r"(?is)<(script|style).*?</\\1>", " ", text)
	text = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", text)
	text = re.sub(r"(?i)</t[dh]>", " | ", text)
	return html.unescape(re.sub(r"<[^>]+>", " ", text))


QUOTE_START = re.compile(
	r"^(on .{5,200} wrote:|-{2,}\s*(original message|forwarded message)\s*-{2,}|_{5,}|from:\s.+|sent from my .+)$", re.I)


def strip_quoted(text: str) -> str:
	"""A reply's own words only: drop "> quoted" lines and everything after "On ... wrote:" or
	"-----Original Message-----", so the earlier order is not read again as part of the new one."""
	out = []
	for line in (text or "").split("\n"):
		s = line.strip()
		if QUOTE_START.match(s):
			break
		if s.startswith(">"):
			continue
		out.append(line)
	return "\n".join(out)


def body_text(payload: dict, forward: bool = False) -> str:
	"""Plain text of a Gmail message payload: the text/plain part, else the HTML part stripped.
	For a forward the forwarded mail is kept (only its "From: / Sent: / To:" block is dropped)."""
	text = _raw_text(payload)
	text = strip_quoted(unforward(text) if forward else text)
	lines = [re.sub(r"[ \t\xa0]+", " ", l).strip() for l in text.replace("\r", "").split("\n")]
	return "\n".join(l for l in lines if l)[:MAX_BODY]


def pdf_attachments(payload: dict) -> list[dict]:
	"""PDF attachments of a Gmail message payload: [{filename, attachment_id, data}] (data only when
	Gmail sent the bytes inline, otherwise fetch by attachment_id)."""
	out = []

	def walk(part):
		name = part.get("filename") or ""
		mime = (part.get("mimeType") or "").lower()
		body = part.get("body") or {}
		if (mime == "application/pdf" or name.lower().endswith(".pdf")) and (body.get("attachmentId") or body.get("data")):
			out.append({"filename": name or "order.pdf", "attachment_id": body.get("attachmentId"), "data": body.get("data")})
		for sub in part.get("parts") or []:
			walk(sub)

	walk(payload or {})
	return out[:MAX_PDFS]


QTY_HEADS = ("qty", "quantity", "qnty", "order qty", "ordered", "pcs", "數量", "数量")
CODE_HEADS = ("code", "sku", "item code", "item no", "item no.", "product code", "article", "ref", "編號", "货号", "貨號")
DESC_HEADS = ("description", "item", "product", "item name", "product name", "name", "品名", "名稱", "描述")
PRICE_HEADS = ("unit price", "price", "u/price", "u. price", "unit cost", "price/unit", "unit rate", "rate", "單價", "单价")
PRICE_COL = re.compile(r"@\s*(?P<price>\d[\d,]*(?:\.\d+)?)")


def is_price_head(cell: str) -> bool:
	"""'Unit Price', 'Unit Price (HKD)', 'Price' are unit price columns; 'Amount' / 'Total' are not."""
	c = re.sub(r"\s*\(.*?\)\s*", "", cell or "").strip()
	return c in PRICE_HEADS


def price_col(price: float) -> list[str]:
	"""The unit price as an extra "@ 12.50" column of an order line, or nothing when there is none."""
	return [f"@ {price:.4f}".rstrip("0").rstrip(".")] if price and price > 0 else []


def _price(text: str) -> float:
	return order_prices.parse_price(text)


def _split_cell(cell, n: int) -> list[str]:
	"""One table cell that holds `n` values (several order lines merged into one row): by line when it
	has `n` lines, else by spaces when it has `n` words; a cell that cannot be split is repeated."""
	text = str(cell or "").strip()
	by_line = [p.strip() for p in text.split("\n") if p.strip()]
	if len(by_line) == n:
		return by_line
	words = text.split()
	if len(words) == n:
		return words
	return [re.sub(r"\s+", " ", text)] * n


def table_to_lines(rows: list[list]) -> list[str]:
	"""Rows of a PDF table -> "CODE | Description | Qty [| @ unit price]" lines for parse_lines. The header
	row (the first that has a quantity column and a description or code column) says which column is which;
	rows before it, rows without a positive number in the quantity column and total rows are skipped.
	A row that merges several order lines (its quantity cell holds several numbers) is split."""
	head = None
	out = []
	for row in rows or []:
		raw = [str(c or "") for c in row]
		if any(len(c) > MAX_CELL for c in raw):
			continue  # a cell with a whole page of text is not a table row
		cells = [re.sub(r"\s+", " ", c).strip() for c in raw]
		low = [c.lower().rstrip(":") for c in cells]
		if head is None:
			qty = next((i for i, c in enumerate(low) if c in QTY_HEADS), None)
			desc = next((i for i, c in enumerate(low) if c in DESC_HEADS), None)
			code = next((i for i, c in enumerate(low) if c in CODE_HEADS), None)
			price = next((i for i, c in enumerate(low) if is_price_head(c)), None)
			if qty is not None and (desc is not None or code is not None):
				head = (code, desc, qty, price)
			continue
		code, desc, qty, price = head
		if qty >= len(cells):
			continue
		qty_text = cells[qty].replace(",", "")
		if not re.fullmatch(rf"(?:{NUM}\s*[^\W\d_]*\s*)+", qty_text):
			continue
		nums = re.findall(NUM, qty_text)
		k = len(nums)
		names = _split_cell(raw[desc], k) if desc is not None and desc < len(raw) else [""] * k
		skus = _split_cell(raw[code], k) if code is not None and code < len(raw) else [""] * k
		prices = _split_cell(raw[price], k) if price is not None and price < len(raw) else [""] * k
		for name, sku, q, pr in zip(names, skus, nums, prices):
			n = float(q)
			if n <= 0 or not (name or sku) or "total" in (name + sku).lower():
				continue
			parts = ([sku, name or sku] if sku else [name]) + [q] + price_col(_price(pr))
			out.append(" | ".join(parts))
	return out


TEXT_ITEM = re.compile(
	rf"^(?P<desc>.+?)\s+(?P<code>\d{{6,12}})\s+(?P<qty>{NUM})\s+(?P<unit>[^\W\d_]+)\s+(?P<price>[\d,]+\.\d+)\s+(?P<amount>[\d,]+\.\d+)\s*$")


TEXT_ITEM_NOCODE = re.compile(
	rf"^(?P<desc>[^\d].*?)\s+(?P<qty>{NUM})\s+(?P<unit>[^\W\d_]+)\s+(?P<price>[\d,]+\.\d+)\s+(?P<amount>[\d,]+\.\d+)(?:\s+(?P<date>\S+))?\s*$")


MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
DATE_RES = [
	re.compile(r"\b(?P<y>20\d\d)-(?P<m>\d{1,2})-(?P<d>\d{1,2})\b"),
	re.compile(r"\b(?P<d>\d{1,2})\s*[./\s-]\s*(?P<mon>[A-Za-z]{3})[A-Za-z]*\.?\s*[./\s,-]\s*(?P<y>20\d\d)\b"),
	re.compile(r"\b(?P<d>\d{1,2})/(?P<m>\d{1,2})/(?P<y>20\d\d)\b"),
]
PO_MARK = re.compile(r"^-{2,}\s*PO\s+(?P<po>\S+?)(?:\s*\|\s*(?P<date>\d{4}-\d{2}-\d{2}))?\s*-{2,}$")


RANGE_RE = re.compile(
	r"\b(?P<d>\d{1,2})\s*(?:[-\u2013~&,]|to)\s*\d{1,2}\s*[./\s-]?\s*(?P<mon>[A-Za-z]{3})[A-Za-z]*\.?(?:\s*[./\s,-]?\s*(?P<y>20\d\d))?\b")
COMPACT_RE = re.compile(r"\b(?P<y>20\d\d)(?P<m>\d{2})(?P<d>\d{2})(?=\D|$)")


def parse_date(text: str, ref: str = "") -> str:
	"""The first date in the text as YYYY-MM-DD, or ''. Reads 2026-10-21, 21/Oct/2026, 21. October 2026,
	21 Oct 2026, 21/10/2026 (day first), 20261021, and a range or list ("25-31 Oct", "27&29 Oct 2026",
	"20261027&29"), which gives its first day. A range without a year takes the year of ref (YYYY-MM-DD).
	Impossible dates give ''."""
	import datetime

	text = text or ""
	m = RANGE_RE.search(text)
	if m:
		g = m.groupdict()
		month = MONTHS.get(g["mon"].lower())
		year = int(g["y"]) if g.get("y") else (int(ref[:4]) if re.match(r"20\d\d", ref or "") else 0)
		if month and year:
			try:
				return datetime.date(year, month, int(g["d"])).isoformat()
			except ValueError:
				pass
	for rx in DATE_RES + [COMPACT_RE]:
		m = rx.search(text)
		if not m:
			continue
		g = m.groupdict()
		month = MONTHS.get(g["mon"].lower()) if g.get("mon") else int(g["m"])
		try:
			return datetime.date(int(g["y"]), month or 0, int(g["d"])).isoformat()
		except (TypeError, ValueError):
			continue
	return ""


def delivery_date_of(page_text: str) -> str:
	"""The delivery date printed in a page's header block ("Delivery Date 21. October 2026"), or ''."""
	for m in re.finditer(r"(?i)deliver\w*(?:\s+date)?\s*[:.]?\s*(.{0,32})", page_text or ""):
		d = parse_date(m.group(1))
		if d:
			return d
	# IKEA / Dairy Farm POs print "Expected Receipt Dat 21. November 202" (label and year clipped):
	# read day and month, take the year from the "Document Date" (not clipped) or any 20yy in the text.
	m = re.search(r"(?i)expected\s+receipt\s+dat\w*\W{0,4}(\d{1,2})\.?\s*([A-Za-z]{3,9})", page_text or "")
	if m:
		doc = re.search(r"(?i)document\s+date\W{0,4}(.{0,32})", page_text)
		ref = parse_date(doc.group(1)) if doc else ""
		if not ref:
			y = re.search(r"\b(20\d\d)\b", page_text)
			ref = y.group(1) + "-01-01" if y else ""
		d = parse_date("%s %s" % (m.group(1), m.group(2)) + " " + ref[:4], ref) if ref else ""
		if d:
			return d
	return ""


PO_NO = re.compile(r"(?i)\b(?:purchase|order|po|document)\s*(?:order\s*)?(?:no\.?|number|#)\s*[:.]?\s*([A-Z0-9][A-Z0-9-]{4,})")
MAX_CONTINUATION = 80


def po_number(page_text: str) -> str:
	"""The purchase order number printed on a page ("Purchase No. X123-456", "ORDER NO.: A1234-56789"), or ''."""
	m = PO_NO.search(page_text or "")
	return m.group(1).upper() if m else ""


def text_item_pages(pages: list[str]) -> list[tuple[str, str, list[str]]]:
	"""Per page: (PO number, delivery date, order lines) for a PDF whose items are plain positioned
	text, one per line, as "description  [item-no]  qty  unit  unit-price  amount [date]" with the
	description wrapping onto short following lines. Reading starts at a header line with "Description"
	and "Quantity" and stops at any line with the word "total"; it carries across pages, so a table
	that continues on the next page is read whole. A page that repeats an earlier page (same PO number,
	same lines) is dropped: a reprinted copy. Different PO numbers are never merged, even with
	identical lines. The unit price is kept as an "| @ price" column, and a line's own date (last column)
	is added as a final "| YYYY-MM-DD" column."""
	out, seen = [], set()
	reading = False
	for page in pages:
		items = []
		for raw in (page or "").split("\n"):
			line = re.sub(r"\s+", " ", raw).strip()
			low = line.lower()
			if not reading:
				reading = "description" in low and "quantity" in low
				continue
			if re.search(r"\btotal\b", low):
				reading = False
				continue
			m = TEXT_ITEM.match(line)
			code = m.group("code") if m else ""
			if not m:
				m = TEXT_ITEM_NOCODE.match(line)
			if m:
				date = parse_date(m.groupdict().get("date") or "")
				items.append([code, m.group("desc").strip(), m.group("qty"), date, _price(m.group("price"))])
			elif items and line and len(line) <= MAX_CONTINUATION and not re.search(r"\d{1,3}(,\d{3})*\.\d{2}\b", line):
				items[-1][1] = f"{items[-1][1]} {line}"
		lines = []
		for c, d, q, dt, pr in items:
			if float(q) > 0:
				parts = ([c] if c else []) + [d, q] + price_col(pr) + ([dt] if dt else [])
				lines.append(" | ".join(parts))
		po = po_number(page)
		key = (po, tuple(lines))
		if po and lines and key in seen:
			continue
		seen.add(key)
		out.append((po, delivery_date_of(page), lines))
	return out


def text_item_lines(text: str) -> list[str]:
	"""All order lines of a PDF's text (pages separated by form feeds), PO markers left out."""
	return [l for _, _, lines in text_item_pages((text or "").split("\f")) for l in lines]


def drop_repeats(lines: list[str]) -> list[str]:
	"""A PO printed twice in one PDF (page 2 repeats page 1) is read once: identical lines in the
	same PDF are dropped, the first one kept."""
	seen, out = set(), []
	for line in lines:
		if line not in seen:
			seen.add(line)
			out.append(line)
	return out


def join_attachment_text(body: str, texts: list[tuple[str, str]]) -> str:
	"""The email body followed by each PDF's text under a "--- Attachment: name ---" line, so the
	same line reader handles both. Each PDF is capped; an empty PDF (a scan) adds only the header."""
	parts = [body] if body else []
	for name, text in texts:
		parts.append(f"--- Attachment: {name} ---")
		lines = [re.sub(r"[ \t\xa0]+", " ", l).strip() for l in (text or "").replace("\r", "").split("\n")]
		parts.append("\n".join(l for l in lines if l)[:MAX_PDF_TEXT])
	return "\n".join(parts)


def _number(text: str) -> float | None:
	m = re.search(NUM, text or "")
	return float(m.group()) if m else None


def _split_code(rest: str) -> tuple[str, str]:
	"""'CK-001 - Butter cookie' / '[CK-001] Butter cookie' -> ('CK-001', 'Butter cookie'); no code -> ('', rest)."""
	rest = rest.strip()
	m = re.match(r"^\[([^\]]{2,32})\]\s*(.+)$", rest)
	if m:
		return m.group(1).strip(), m.group(2).strip()
	m = re.match(r"^(\S+)\s*[-–:]\s+(.+)$", rest)
	if m and CODE_RE.match(m.group(1)) and any(c.isdigit() for c in m.group(1)):
		return m.group(1), m.group(2).strip()
	m = re.match(r"^(\S+)\s+(.+)$", rest)
	if m and CODE_RE.match(m.group(1)) and any(c.isdigit() for c in m.group(1)) and m.group(1).upper() == m.group(1):
		return m.group(1), m.group(2).strip()
	return "", rest


def parse_lines(text: str) -> tuple[list[dict], list[str]]:
	"""Order lines [{"external_sku", "description", "qty", "po_rate", "po_no", "delivery_date"}] and the lines
	that could not be read. "po_rate" is the customer's unit price from an "@ 12.50" column (0 = none)."""
	lines, unparsed = [], []
	po, po_date = "", ""
	for raw in (text or "").split("\n"):
		mark = PO_MARK.match(raw.strip())
		if mark:
			po, po_date = mark.group("po"), mark.group("date") or ""
			continue
		line = raw.strip(" \t-•*")
		if not line or len(line) > 200 or re.match(r"(?i)^(sub\s*)?total\b", line):
			continue
		if "|" in line or "\t" in line:
			cols = [c.strip() for c in re.split(r"\||\t", line) if c.strip()]
			line_date = ""
			if cols and re.fullmatch(r"\d{4}-\d{2}-\d{2}", cols[-1]):
				line_date = cols.pop()
			po_rate = 0.0
			if cols and PRICE_COL.fullmatch(cols[-1]):
				po_rate = _price(cols.pop())
			if not cols or {c.lower() for c in cols} & HEADER_WORDS and _number(" ".join(cols)) is None:
				continue
			qty = _number(cols[-1]) if len(cols) >= 2 and re.fullmatch(rf"{NUM}\s*[A-Za-z]*", cols[-1]) else None
			if qty and qty > 0:
				cols = cols[:-1]
				code, name = (cols[0], cols[1]) if len(cols) >= 2 else ("", cols[0])
				lines.append({"external_sku": code, "description": name, "qty": qty, "po_rate": po_rate,
				              "po_no": po, "delivery_date": line_date or po_date})
				continue
			digits = any(c.isdigit() for c in line)
			if "@" in line or re.search(r"\+\d", line) or (len(cols) >= 4 and digits) or (not digits and " / " in line):
				continue  # address / branch list / phone / e-mail signature, not an order line
			unparsed.append(raw.strip())
			continue
		u = UNIT_ROW.match(line)
		if u:
			qty = float(u.group("qty").replace(",", ""))
			if qty <= 0:
				unparsed.append(raw.strip())
				continue
			lines.append({"external_sku": u.group("code"), "description": u.group("name").strip(), "qty": qty,
			              "po_rate": _price(u.group("price")), "po_no": po, "delivery_date": po_date})
			continue
		m = QTY_FIRST.match(line)
		if m:
			qty, rest = float(m.group("qty")), m.group("rest")
		else:
			m = QTY_LAST.match(line)
			if not m:
				continue  # chatter ("Hi", "Thanks"): only lines that look like an order line count
			qty, rest = float(m.group("qty")), m.group("rest")
		if qty <= 0:
			unparsed.append(raw.strip())
			continue
		code, name = _split_code(rest)
		lines.append({"external_sku": code, "description": name, "qty": qty, "po_rate": 0.0, "po_no": po, "delivery_date": po_date})
	return lines, unparsed


# --- who really sent it: Google Group rewrites and forwards ---------------------------------

# Google Groups rewrites the sender as "'Lau, Jackison' via Orders" <orders@...> (the quotes are its own)
VIA_NAME = re.compile(r"^\s*\"?'(?P<name>[^']+)'\s+via\s+[^<\"]+", re.I)
FORWARD_SUBJECT = re.compile(r"^\s*(fwd?|fw|轉寄|转发)\s*[:：]", re.I)
FORWARD_MARK = re.compile(r"^\s*(-{2,}\s*forwarded message\s*-{2,}|-{2,}\s*original message\s*-{2,}|_{5,}|begin forwarded message:)\s*$", re.I)
FORWARD_HEAD = re.compile(r"^\s*(from|sent|date|to|cc|subject|寄件者|寄件日期|收件者|主旨|发件人|收件人|主题)\s*[:：]\s*(?P<value>.*)$", re.I)


def _own(address: str, own: str | None) -> bool:
	"""True when the address is one of ours: an entry of `own` (addresses, or domains with sub-domains)."""
	address = (address or "").strip().lower()
	for e in re.split(r"[,\s;]+", own or ""):
		e = e.strip().lower()
		if not e:
			continue
		if "@" in e.lstrip("@"):
			if address == e:
				return True
		else:
			d = e.lstrip("@")
			if address.endswith("@" + d) or address.endswith("." + d):
				return True
	return False


def is_forward(subject: str) -> bool:
	return bool(FORWARD_SUBJECT.match(subject or ""))


def _raw_text(payload: dict) -> str:
	plain, rich = [], []

	def walk(part):
		mime = (part.get("mimeType") or "").lower()
		data = (part.get("body") or {}).get("data")
		if mime == "text/plain" and data:
			plain.append(_b64(data))
		elif mime == "text/html" and data:
			rich.append(_strip_html(_b64(data)))
		for sub in part.get("parts") or []:
			walk(sub)

	walk(payload or {})
	return ("\n".join(plain) if plain else "\n".join(rich)).replace("\r", "")


def forwarded_sender(text: str) -> tuple[str, str]:
	"""(name, address) of the first "From:" in a forwarded block (Gmail, Outlook, Apple Mail),
	else ("", ""). Outlook writes "From: Lau, Jackison <j@x.com>" or "From: j@x.com"."""
	lines = (text or "").split("\n")
	for i, line in enumerate(lines):
		if not FORWARD_MARK.match(line.strip()):
			continue
		for nxt in lines[i + 1:i + 8]:
			m = FORWARD_HEAD.match(nxt.replace("*", ""))
			if m and m.group(1).lower() in ("from", "寄件者", "发件人"):
				value = m.group("value").strip()
				# Outlook may write "Name [mailto:a@x.com]"
				value = re.sub(r"\[mailto:([^\]]+)\]", r"<\1>", value)
				name, addr = parse_sender(value)
				if "@" in addr:
					return name.strip("'\" "), addr
	return "", ""


def unforward(text: str) -> str:
	"""The text of a forwarded mail with the forward's header block ("From: / Sent: / To: / Subject:")
	taken out, so the order inside the forward is read like the order of a direct mail."""
	out, lines, i = [], (text or "").split("\n"), 0
	while i < len(lines):
		line = lines[i]
		if FORWARD_MARK.match(line.strip()):
			j = i + 1
			while j < len(lines) and (not lines[j].strip() or FORWARD_HEAD.match(lines[j].replace("*", ""))):
				j += 1
			if j > i + 1 and any(FORWARD_HEAD.match(l.replace("*", "")) for l in lines[i + 1:j]):
				i = j
				continue
		out.append(line)
		i += 1
	return "\n".join(out)


def original_sender(payload: dict, subject: str, own: str | None = None) -> tuple[str, str, str]:
	"""(name, address, via) of the person who really sent the order.

	- A Google Group that rewrites the sender ("'Lau, Jackison' via Orders" <orders@ours>) keeps the
	  author in X-Original-From, Reply-To or X-Original-Sender.
	- A forward (Fwd: / FW:) from one of our own addresses (`own`) carries the author in the
	  forwarded block's "From:" line.
	`via` is the address the mail came through when it is not the author's own, else ""."""
	raw_from = header(payload, "From")
	name, addr = parse_sender(raw_from)
	via = VIA_NAME.match(raw_from or "")
	if via or header(payload, "X-Original-From"):
		for h in ("X-Original-From", "Reply-To", "X-Original-Sender"):
			n, a = parse_sender(header(payload, h))
			if a and "@" in a and a != addr and not _own(a, own):
				return (n or (via.group("name") if via else "") or a), a, addr
		if via:
			name = via.group("name")
	if is_forward(subject) and (_own(addr, own) or via):
		n, a = forwarded_sender(_raw_text(payload))
		if a and not _own(a, own) and a != addr:
			return (n or a), a, addr
	if via:
		return name, "", addr
	return name, addr, ""


# --- which outlet: names and addresses found in the order -------------------------------------

def _norm(text: str) -> str:
	return " " + re.sub(r"[^0-9a-z㐀-鿿]+", " ", (text or "").lower()).strip() + " "


MIN_PHRASE = 5  # "IKEA" alone is too common to name one outlet


def match_outlet(text: str, customers: list[tuple]) -> str | None:
	"""The customer whose name, order name or address line appears in the order text (whole words);
	None when nothing matches or two customers tie for the best match.
	`customers` = [(customer, [phrases...])] or [(customer, [phrases...], [names in order emails...])].
	A name someone typed under "Names in order emails" beats any customer name or address line (so the
	outlet "L4 Kitchen" wins over the parent company named in the same PO); then the longest match wins."""
	hay = _norm(text)
	best, best_score, tie = None, (0, 0), False
	for row in customers:
		customer, phrases = row[0], row[1]
		chosen = row[2] if len(row) > 2 else []
		score = (0, 0)
		for rank, group in ((0, phrases), (1, chosen)):
			for p in group:
				p = _norm(p)
				if len(p.strip()) >= MIN_PHRASE and p in hay:
					score = max(score, (rank, len(p.strip())))
		if score == (0, 0):
			continue
		if score > best_score:
			best, best_score, tie = customer, score, False
		elif score == best_score and customer != best:
			tie = True
	return None if tie else best


def order_names(value: str | None) -> list[str]:
	"""A customer's "names in order emails" field: one name per line (or separated by ";")."""
	return [p.strip() for p in re.split(r"[\n;]+", value or "") if p.strip()]


def fetch_pdfs(attachments: list[dict], fetch) -> tuple[list[tuple[str, bytes]], list[str]]:
	"""(name, bytes) of each attachment `fetch` returns, and the names of those it raised on."""
	files, failed = [], []
	for att in attachments:
		try:
			files.append((att["filename"], fetch(att)))
		except Exception:
			failed.append(att["filename"])
	return files, failed
