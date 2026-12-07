import base64

from happy_kitchen.hk_operations import email_orders as eo
from happy_kitchen.hk_operations import sku


def _b64(text):
	return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def test_parse_sender_and_allow_list():
	assert eo.parse_sender('"Cafe A" <Orders@CafeA.com>') == ("Cafe A", "orders@cafea.com")
	assert eo.parse_sender("") == ("", "")
	assert eo.parse_sender("'Lau, Jackison' via Orders <orders@x.hk>") == ("Lau, Jackison' via Orders", "orders@x.hk")
	assert eo.parse_sender("Lau, Jackison <J.Lau@ikea.com.hk>") == ("Lau, Jackison", "j.lau@ikea.com.hk")
	assert eo.sender_allowed("a@x.com", "")
	assert eo.sender_allowed("a@x.com", "b@y.com, a@x.com")
	assert eo.sender_allowed("a@x.com", "@x.com")
	assert not eo.sender_allowed("a@evil-x.com", "@x.com\nb@y.com")


def test_body_text_prefers_plain_and_strips_html():
	plain = {"mimeType": "multipart/alternative", "parts": [
		{"mimeType": "text/plain", "body": {"data": _b64("12 x Brownie\r\n\r\nThanks")}},
		{"mimeType": "text/html", "body": {"data": _b64("<p>ignored</p>")}}]}
	assert eo.body_text(plain) == "12 x Brownie\nThanks"
	rich = {"mimeType": "text/html", "body": {"data": _b64("<table><tr><td>CK-1</td><td>Cookie</td><td>24</td></tr></table>")}}
	assert "CK-1 | Cookie | 24" in eo.body_text(rich).replace("  ", " ")


def test_parse_lines_formats():
	text = "\n".join([
		"Hi team, please send for Friday:",
		"Code | Product | Qty",
		"CK-001 | Butter cookie | 24",
		"BR-7 | Sourdough loaf | 6 pcs",
		"12 x Chocolate brownie",
		"Almond croissant x 30",
		"5 x [PS-12] Pistachio swirl",
		"BR-9 - Rye loaf x 4",
		"Thanks!",
	])
	lines, unparsed = eo.parse_lines(text)
	assert unparsed == []
	assert [(l["external_sku"], l["description"], l["qty"]) for l in lines] == [
		("CK-001", "Butter cookie", 24), ("BR-7", "Sourdough loaf", 6), ("", "Chocolate brownie", 12),
		("", "Almond croissant", 30), ("PS-12", "Pistachio swirl", 5), ("BR-9", "Rye loaf", 4)]


def test_parse_lines_flags_what_it_cannot_read():
	lines, unparsed = eo.parse_lines("CK-001 | Butter cookie | a dozen\n0 x Nothing\nJust some chatter")
	assert lines == []
	assert unparsed == ["CK-001 | Butter cookie | a dozen", "0 x Nothing"]


def test_next_internal_sku():
	assert sku.next_code([]) == "SKU-0001"
	assert sku.next_code(["SKU-0009", "SKU-0002", "ING-099", "SKU-x"]) == "SKU-0010"


def test_strip_quoted_keeps_only_the_new_words():
	reply = "Please make it 18 x Brownie\n\nOn Mon, 19 Oct 2026 at 10:00, Amy <a@x.com> wrote:\n> 12 x Brownie\n> Thanks"
	assert eo.strip_quoted(reply) == "Please make it 18 x Brownie\n"
	assert eo.strip_quoted("> 12 x Brownie\n6 x Scone") == "6 x Scone"
	assert eo.strip_quoted("12 x Brownie\n-----Original Message-----\n12 x Brownie") == "12 x Brownie"


def test_table_to_lines_uses_the_header_row():
	rows = [
		["Purchase Order 123", None, None],
		["Item Code", "Description", "Qty", "Unit"],
		["CK-001", "Butter cookie", "12", "box"],
		["", "Delivery note", "", ""],
		["CK-002", "Brownie\ntray", "1,200", "pcs"],
		["", "Total", "1212", ""],
		["CK-003", "Zero", "0", "pcs"],
	]
	assert eo.table_to_lines(rows) == ["CK-001 | Butter cookie | 12", "CK-002 | Brownie tray | 1200"]
	lines, unparsed = eo.parse_lines("\n".join(eo.table_to_lines(rows)))
	assert [(l["external_sku"], l["description"], l["qty"]) for l in lines] == [
		("CK-001", "Butter cookie", 12), ("CK-002", "Brownie tray", 1200)]
	assert unparsed == []


def test_table_without_a_quantity_column_gives_nothing():
	assert eo.table_to_lines([["Name", "Price"], ["Brownie", "5"]]) == []


def test_table_description_only():
	assert eo.table_to_lines([["Product", "Quantity"], ["Brownie", "6"]]) == ["Brownie | 6"]


def test_pdf_attachments_and_joined_text():
	payload = {"mimeType": "multipart/mixed", "parts": [
		{"mimeType": "text/plain", "body": {"data": "SGk="}},
		{"mimeType": "application/pdf", "filename": "PO-9.pdf", "body": {"attachmentId": "att1"}},
		{"mimeType": "image/png", "filename": "logo.png", "body": {"attachmentId": "att2"}},
	]}
	atts = eo.pdf_attachments(payload)
	assert [(a["filename"], a["attachment_id"]) for a in atts] == [("PO-9.pdf", "att1")]
	text = eo.join_attachment_text("Hi", [("PO-9.pdf", "CK-001 | Cookie | 3"), ("scan.pdf", "")])
	assert "--- Attachment: PO-9.pdf ---" in text and "--- Attachment: scan.pdf ---" in text
	lines, unparsed = eo.parse_lines(text)
	assert [(l["external_sku"], l["qty"]) for l in lines] == [("CK-001", 3)] and unparsed == []


LAYOUT_A = """Purchase Order
Supplier Item Unit
No. Description No. Quantity Packing Size Unit Price Amount
Butter cookie box 123456789 12 box 10.50 126.00
tin of 24
Brownie tray 987654321 6 pcs 99.00 594.00
Total HKD 720.00
Page 1 of 1
"""


def test_text_item_lines_reads_positioned_text_with_wrapping_descriptions():
	lines = eo.text_item_lines(LAYOUT_A)
	assert lines == ["123456789 | Butter cookie box tin of 24 | 12 | @ 10.5", "987654321 | Brownie tray | 6 | @ 99"]
	parsed, unparsed = eo.parse_lines("\n".join(lines))
	assert [(l["external_sku"], l["description"], l["qty"]) for l in parsed] == [
		("123456789", "Butter cookie box tin of 24", 12), ("987654321", "Brownie tray", 6)]
	assert [l["po_rate"] for l in parsed] == [10.5, 99]
	assert unparsed == []


def test_text_item_lines_needs_the_header():
	assert eo.text_item_lines("Butter cookie 123456789 12 box 10.50 126.00") == []


def test_table_row_with_merged_order_lines_is_split():
	rows = [
		["Product Code", "Description", "Order Unit", "QTY", "Unit Price", "Total"],
		["1111111111 2222222222", "Flour 25kg\nSugar 10kg", "CS PK", "12.000 6.500", "9.99 5.00", "119.88 32.50"],
		["3333333333", "Eggs tray", "TR", "30.000", "4.00", "120.00"],
	]
	assert eo.table_to_lines(rows) == [
		"1111111111 | Flour 25kg | 12.000 | @ 9.99", "2222222222 | Sugar 10kg | 6.500 | @ 5", "3333333333 | Eggs tray | 30.000 | @ 4"]


def test_table_without_code_column_and_decimal_quantity():
	rows = [["Description", "Quantity", "Unit", "Unit Price", "Amount", "Del. Date"],
	        ["Lemon tart", "9.50", "Pcs", "12.00", "114.00", "21/Oct/2026"]]
	assert eo.table_to_lines(rows) == ["Lemon tart | 9.50 | @ 12"]


def test_up_to_eight_pdfs_are_listed():
	parts = [{"mimeType": "application/pdf", "filename": f"{i}.pdf", "body": {"attachmentId": f"a{i}"}} for i in range(6)]
	assert len(eo.pdf_attachments({"parts": parts})) == 6


def test_table_quantity_cell_with_its_unit():
	rows = [["Description", "Quantity", "Unit Price", "Amount"], ["Lemon tart", "9.50 Pcs", "12.00", "114.00"]]
	assert eo.table_to_lines(rows) == ["Lemon tart | 9.50 | @ 12"]


def test_text_items_without_item_code():
	text = "Description Quantity Unit Unit Price Amount Del. Date\nLemon tart large 9.50 Pcs 12.00 114.00 21/Oct/2026\nTotal: 114.00\n"
	assert eo.text_item_lines(text) == ["Lemon tart large | 9.50 | @ 12 | 2026-10-21"]


def test_text_item_with_its_own_date():
	text = "Description Quantity Unit Unit Price Amount Del. Date\nLemon tart 9.50 Pcs 12.00 114.00 21/Oct/2026\n"
	assert eo.text_item_lines(text) == ["Lemon tart | 9.50 | @ 12 | 2026-10-21"]
	lines, _ = eo.parse_lines("--- PO A1-12345 | 2026-10-25 ---\nLemon tart | 9.50 | @ 12 | 2026-10-21\nCake | 2")
	assert [(l["po_no"], l["delivery_date"], l["qty"], l["po_rate"]) for l in lines] == [
		("A1-12345", "2026-10-21", 9.5, 12), ("A1-12345", "2026-10-25", 2, 0)]


def test_total_lines_are_not_unparsed():
	lines, unparsed = eo.parse_lines("Total | 114.00\nSub Total 5 x 3\nBrownie | 4")
	assert [(l["description"], l["qty"]) for l in lines] == [("Brownie", 4)] and unparsed == []


def test_a_huge_cell_is_not_a_table_row_and_text_is_used():
	rows = [["Description", "Quantity", "Unit", "Unit Price", "Amount"],
	        ["Terms and conditions " * 40, "9.99", "x", "1", "2"]]
	assert eo.table_to_lines(rows) == []


def test_repeated_page_lines_are_read_once():
	assert eo.drop_repeats(["A | x | 1", "B | y | 2", "A | x | 1"]) == ["A | x | 1", "B | y | 2"]


def _page(po, rows):
	return f"Purchase Order\nPurchase No. {po}\nNo. Description No. Quantity Unit Unit Price Amount\n" + "\n".join(rows) + "\nTotal HKD 1.00\n"


def test_same_po_printed_twice_is_read_once_but_different_pos_are_kept():
	row = "Butter cookie 123456789 12 box 10.50 126.00"
	pages = [_page("AB1-0001", [row]), _page("AB1-0001", [row]), _page("AB1-0002", [row]), _page("AB1-0003", [row])]
	got = eo.text_item_pages(pages)
	assert [po for po, _, _ in got] == ["AB1-0001", "AB1-0002", "AB1-0003"]
	assert all(lines == ["123456789 | Butter cookie | 12 | @ 10.5"] for _, _, lines in got)


def test_table_that_continues_on_the_next_page_is_read_whole():
	p1 = "Description Quantity Unit Unit Price Amount\nCookie 123456789 1 box 1.00 1.00\n"
	p2 = "Page 2\nCake 987654321 2 box 2.00 4.00\nTotal 5.00\n"
	assert [l for _, _, ls in eo.text_item_pages([p1, p2]) for l in ls] == ["123456789 | Cookie | 1 | @ 1", "987654321 | Cake | 2 | @ 2"]


def test_wrapped_description_stays_short_and_terms_text_is_not_swallowed():
	text = ("Description Quantity Unit Unit Price Amount\nLemon tart 9.50 Pcs 12.00 114.00\n"
	        "Item Total: 114.00\n" + "Terms and conditions apply to every order. " * 30 + "\n")
	assert eo.text_item_lines(text) == ["Lemon tart | 9.50 | @ 12"]


def test_po_number():
	assert eo.po_number("ORDER NO.: A1234-56789 x") == "A1234-56789"
	assert eo.po_number("Purchase No. AB12-3456789") == "AB12-3456789"
	assert eo.po_number("nothing here") == ""


def test_signature_pipe_lines_are_not_unparsed():
	text = "Unit 1, Block 2 | 99 Some Road | Kowloon | Hong Kong\nTel: +852 1234 5678 | Email: a@b.com\nBrownie | 4"
	lines, unparsed = eo.parse_lines(text)
	assert [(l["description"], l["qty"]) for l in lines] == [("Brownie", 4)] and unparsed == []


def test_dates_and_delivery_date_of_a_page():
	assert eo.parse_date("21. October 2026") == "2026-10-21"
	assert eo.parse_date("21/Oct/2026") == "2026-10-21"
	assert eo.parse_date("21/10/2026") == "2026-10-21"
	assert eo.parse_date("2026-10-21") == "2026-10-21"
	assert eo.parse_date("31/02/2026") == "" and eo.parse_date("soon") == ""


def test_parse_date_ranges_and_compact():
	assert eo.parse_date("25-31 Oct 2026") == "2026-10-25"
	assert eo.parse_date("27&29 Oct 2026") == "2026-10-27"
	assert eo.parse_date("25-31 Oct", "2026-10-24") == "2026-10-25"
	assert eo.parse_date("25-31 Oct") == ""
	assert eo.parse_date("20261027&29") == "2026-10-27"
	assert eo.parse_date("21 Oct 2026") == "2026-10-21"
	assert eo.delivery_date_of("Order Date 20 Oct 2026\nDelivery Date 25. October 2026\n") == "2026-10-25"
	assert eo.delivery_date_of("no dates") == ""
	clipped = "Document Date 16. November 2026\nExpected Receipt Dat 21. November 202\n"
	assert eo.delivery_date_of(clipped) == "2026-11-21"


def test_po_markers_split_lines_by_po():
	text = "--- PO A-11111 | 2026-10-21 ---\nCookie | 1\n--- PO A-22222 | 2026-10-22 ---\nCookie | 3\nCake | 2"
	lines, _ = eo.parse_lines(text)
	assert [(l["po_no"], l["delivery_date"], l["qty"]) for l in lines] == [
		("A-11111", "2026-10-21", 1), ("A-22222", "2026-10-22", 3), ("A-22222", "2026-10-22", 2)]
	plain, _ = eo.parse_lines("Cookie | 1")
	assert plain[0]["po_no"] == "" and plain[0]["delivery_date"] == ""


def test_search_query_label_only():
	assert eo.search_query("Orders", 14) == 'label:"Orders" newer_than:14d'
	assert eo.search_query('Or"ders', 0, "") == 'label:"Orders" newer_than:14d'


def test_search_query_extra_senders():
	q = eo.search_query("Orders", 7, "plaza-network.com, @Shop.example\nbuyer@x.example plaza-network.com")
	assert q == '(label:"Orders" OR from:plaza-network.com OR from:shop.example OR from:buyer@x.example) newer_than:7d'


def test_search_query_drops_unsafe_entries():
	q = eo.search_query("Orders", 14, 'a.com) (label:"x" or ok.com')
	assert q == '(label:"Orders" OR from:ok.com) newer_than:14d'


def test_skip_reply():
	hdr = lambda **h: {"headers": [{"name": k.replace("_", "-"), "value": v} for k, v in h.items()]}
	f = eo.skip_reply
	own = "happyconceptsfood.hk"
	assert f("a@happyconceptsfood.hk", "Re: Order", hdr(), False, own)
	assert f("a@mail.happyconceptsfood.hk", "回覆: 訂單", hdr(), False, "@" + own)
	assert f("a@happyconceptsfood.hk", "Order", hdr(In_Reply_To="<x@y>"), False, own)
	assert not f("a@happyconceptsfood.hk", "Re: Order", hdr(), True, own)  # carries a PDF
	assert not f("a@happyconceptsfood.hk", "Fwd: PO 12", hdr(), False, own)  # a forward
	assert not f("a@nothappyconceptsfood.hk", "Re: Order", hdr(), False, own)
	assert not f("b@x.com", "Re: Order", hdr(), False, "a@x.com") and f("a@x.com", "RE: x", hdr(), False, "a@x.com")
	assert not f("a@happyconceptsfood.hk", "Re: Order", hdr(), False, "")


def test_review_reasons_by_status():
	assert eo.review_reasons("Draft order", 3, 0, True, 1, True)
	assert any("by hand" in r for r in eo.review_reasons("Done by hand", 0, 0, False, 0, False))
	assert eo.review_reasons("Needs review", 0, 0, False, 1, False) != eo.review_reasons("Needs review", 0, 0, False, 0, False)
	assert any("{unparsed} line(s)" in r for r in eo.review_reasons("Needs review", 3, 2, True, 1, True))
	assert eo.review_reasons("Failed", 0, 0, False, 0, False)


def test_review_reasons_order_confirmed():
	assert eo.review_reasons("Order confirmed", 2, 0, True, 1, True)


def test_search_query_to_address_and_blank_label():
	q = eo.search_query("Orders", 14, "to:Orders@Happyconceptsfood.hk plaza-network.com")
	assert q == '(label:"Orders" OR to:orders@happyconceptsfood.hk OR deliveredto:orders@happyconceptsfood.hk OR from:plaza-network.com) newer_than:14d'
	assert eo.search_query("", 7, "to:orders@x.hk") == '(to:orders@x.hk OR deliveredto:orders@x.hk) newer_than:7d'
	assert eo.search_query("", 7) == "newer_than:7d"


def test_unit_price_column_is_read():
	rows = [["Item Code", "Description", "Qty", "Unit Price (HKD)", "Amount"],
	        ["CK-001", "Butter cookie", "12", "1,050.50", "12,606.00"],
	        ["CK-002", "Brownie", "3", "", ""]]
	assert eo.table_to_lines(rows) == ["CK-001 | Butter cookie | 12 | @ 1050.5", "CK-002 | Brownie | 3"]
	lines, unparsed = eo.parse_lines("\n".join(eo.table_to_lines(rows)) + "\nCK-3 | Cake | 2 | @ 7.25\n4 x Scone")
	assert [(l["external_sku"], l["qty"], l["po_rate"]) for l in lines] == [
		("CK-001", 12, 1050.5), ("CK-002", 3, 0), ("CK-3", 2, 7.25), ("", 4, 0)]
	assert unparsed == []


def test_amount_or_total_column_is_not_the_unit_price():
	rows = [["Description", "Qty", "Amount"], ["Brownie", "3", "30.00"]]
	assert eo.table_to_lines(rows) == ["Brownie | 3"]
	assert eo.is_price_head("unit price (hkd)") and eo.is_price_head("單價") and not eo.is_price_head("amount")


def test_review_reasons_price_warnings():
	from happy_kitchen.hk_operations import order_prices as op

	got = eo.review_reasons("Draft order", 3, 0, True, 1, True, {op.DIFFERS: 2, op.USED: 1, op.NONE: 1})
	assert any("{differs} line(s)" in r for r in got) and any("{used} line(s)" in r for r in got)
	assert any("{none} line(s)" in r for r in got)
	assert not any("price" in r for r in eo.review_reasons("Draft order", 3, 0, True, 1, True, {op.SAME: 3}))
	assert not any("price" in r for r in eo.review_reasons("Ignored", 3, 0, True, 1, True, {op.DIFFERS: 1}))

def _payload(headers, text):
	return {"mimeType": "text/plain", "headers": [{"name": k, "value": v} for k, v in headers],
	        "body": {"data": _b64(text)}}


def test_original_sender_google_group_rewrite():
	p = _payload([("From", "'Lau, Jackison' via Orders <orders@happyconceptsfood.hk>"),
	              ("X-Original-From", '"Lau, Jackison" <Jackison.Lau@ikea.com.hk>'),
	              ("Reply-To", "Jackison.Lau@ikea.com.hk")], "PO attached")
	assert eo.original_sender(p, "IKEA PO 123", "happyconceptsfood.hk") == (
		"Lau, Jackison", "jackison.lau@ikea.com.hk", "orders@happyconceptsfood.hk")
	# only Reply-To kept
	p = _payload([("From", "'Chef W' via Orders <orders@happyconceptsfood.hk>"), ("Reply-To", "chef@whotels.com")], "")
	assert eo.original_sender(p, "PO", "happyconceptsfood.hk") == ("Chef W", "chef@whotels.com", "orders@happyconceptsfood.hk")
	# no author address anywhere: the name only, never the group address
	p = _payload([("From", "'Chef W' via Orders <orders@happyconceptsfood.hk>")], "")
	assert eo.original_sender(p, "PO", "happyconceptsfood.hk") == ("Chef W", "", "orders@happyconceptsfood.hk")


def test_original_sender_direct_mail_unchanged():
	p = _payload([("From", '"Cafe A" <orders@cafea.com>'), ("Reply-To", "boss@cafea.com")], "12 x Brownie")
	assert eo.original_sender(p, "Order", "happyconceptsfood.hk") == ("Cafe A", "orders@cafea.com", "")
	# a name with "via" in it is not a Google Group
	p = _payload([("From", "Trattoria via Roma <info@viaroma.hk>"), ("Reply-To", "boss@viaroma.hk")], "")
	assert eo.original_sender(p, "Order", "happyconceptsfood.hk") == ("Trattoria via Roma", "info@viaroma.hk", "")
	assert eo.VIA_NAME.match("'Lau, Jackison' via Orders") and not eo.VIA_NAME.match("Trattoria via Roma")


GMAIL_FWD = """FYI

---------- Forwarded message ---------
From: Ritz Purchasing <purchasing@ritzcarlton.com>
Date: Mon, 26 Oct 2026 at 10:01
Subject: PO HKPO123
To: <sales@happyconceptsfood.hk>

Please deliver:
CK-001 | Butter cookie | 24
"""

OUTLOOK_FWD = """Order below

________________________________
From: Lau, Jackison <jackison.lau@ikea.com.hk>
Sent: Monday, October 26, 2026 10:00 AM
To: Sales <sales@happyconceptsfood.hk>
Subject: IKEA PO

12 x Chocolate brownie
"""


def test_forwarded_sender_and_body():
	assert eo.forwarded_sender(GMAIL_FWD) == ("Ritz Purchasing", "purchasing@ritzcarlton.com")
	assert eo.forwarded_sender(OUTLOOK_FWD) == ("Lau, Jackison", "jackison.lau@ikea.com.hk")
	assert eo.forwarded_sender("From: x@y.com\n12 x Cake") == ("", "")
	assert eo.forwarded_sender("-----Original Message-----\nFrom: Bob [mailto:bob@x.com]\n") == ("Bob", "bob@x.com")
	p = _payload([("From", "Francisco <francisco@happyconceptsfood.hk>")], GMAIL_FWD)
	assert eo.original_sender(p, "Fwd: PO HKPO123", "happyconceptsfood.hk") == (
		"Ritz Purchasing", "purchasing@ritzcarlton.com", "francisco@happyconceptsfood.hk")
	# a forward from someone who is not us keeps its sender
	p = _payload([("From", "Boss <boss@cafea.com>")], GMAIL_FWD)
	assert eo.original_sender(p, "Fwd: PO", "happyconceptsfood.hk")[1] == "boss@cafea.com"
	# a forward of our own colleague's mail is not an outside author
	p = _payload([("From", "A <a@happyconceptsfood.hk>")], GMAIL_FWD.replace("purchasing@ritzcarlton.com", "b@happyconceptsfood.hk"))
	assert eo.original_sender(p, "Fwd: PO", "happyconceptsfood.hk")[1] == "a@happyconceptsfood.hk"
	# the forwarded order is read; the forward's header block is not
	body = eo.body_text(_payload([], GMAIL_FWD), forward=True)
	assert "CK-001 | Butter cookie | 24" in body and "purchasing@" not in body
	assert "12 x Chocolate brownie" in eo.body_text(_payload([], OUTLOOK_FWD), forward=True)
	assert "Butter cookie" not in eo.body_text(_payload([], GMAIL_FWD))  # a reply still drops quoted mail
	assert eo.is_forward("FW: PO") and eo.is_forward("Fwd: x") and eo.is_forward("轉寄: x") and not eo.is_forward("Re: x")


def test_match_outlet():
	customers = [
		("W HOTEL", ["W HOTEL", "W Hong Kong"]),
		("IKEA KOWLOON BAY", ["IKEA Kowloon Bay", "Unit 1, Megabox, 38 Wang Chiu Road"]),
		("IKEA CAUSEWAY BAY", ["IKEA Causeway Bay"]),
		("DAIRY FARM", ["Dairy Farm"]),
		("PLAZA PREMIUM LOUNGE HKG - AMEX", ["PLAZA PREMIUM LOUNGE HKG - AMEX", ""]),
	]
	assert eo.match_outlet("Deliver to: W Hong Kong, 1 Austin Road West", customers) == "W HOTEL"
	assert eo.match_outlet("Ship to Unit 1, MegaBox, 38 Wang Chiu Road, Kowloon Bay", customers) == "IKEA KOWLOON BAY"
	# the outlet beats the parent company named on the same PO (longest match)
	assert eo.match_outlet("Dairy Farm Co Ltd\nDeliver to IKEA Kowloon Bay", customers) == "IKEA KOWLOON BAY"
	# two outlets named equally: no guess
	assert eo.match_outlet("IKEA Kowloon Bay / IKEA Kowloon Tsi", customers + [("IKEA KT", ["IKEA Kowloon Tsi"])]) is None
	assert eo.match_outlet("nothing here", customers) is None
	# whole words only: "w" inside another word is not W HOTEL; short phrases never match
	assert eo.match_outlet("Swhotel Group", customers) is None
	assert eo.match_outlet("ABC", [("ABC LTD", ["ABC"])]) is None
	assert eo.match_outlet("IKEA order", [("IKEA", ["IKEA"])]) is None
	# a typed "name in order emails" beats a longer customer name (the parent company on the same PO)
	kbs = [("THE DAIRY FARM COMPANY LIMITED", ["The Dairy Farm Company Limited"]),
	       ("DFI - KBS KITCHEN", ["THE DAIRY FARM COMPANY LIMITED - KBS KITCHEN"], ["L4 Kitchen", "L4 CK&Cafe"]),
	       ("DFI - KBS CAFE", ["THE DAIRY FARM COMPANY LIMITED - KBS CAFE"], [])]
	po = "IKEA KBS IFS order _ Happy Concept _ Oct 24＆27 _ L4 CK＆Cafe\nThe Dairy Farm Company Limited\nDeliver to L4 Kitchen"
	assert eo.match_outlet(po, kbs) == "DFI - KBS KITCHEN"
	assert eo.match_outlet("The Dairy Farm Company Limited", kbs) == "THE DAIRY FARM COMPANY LIMITED"
	assert eo.match_outlet("L4 Kitchen / L4 Cafe", kbs + [("DFI - KBS CAFE2", [], ["L4 Cafe"])]) == "DFI - KBS KITCHEN"
	assert eo.order_names("W Hong Kong\n Kowloon Bay, IKEA \n\n") == ["W Hong Kong", "Kowloon Bay, IKEA"]


def test_parse_lines_sodexo_row():
	text = "--- PO P90S6SR5 | 2026-11-07 ---\n1 CA05N4HA Black Sesame Roll 200.00 個 4.00 800.00\n2 RC016 Chocolate Chunk Cookie 1,200.00 pcs 3.00 3,600.00"
	lines, unparsed = eo.parse_lines(text)
	assert unparsed == []
	assert [(l["external_sku"], l["description"], l["qty"], l["po_rate"], l["po_no"], l["delivery_date"]) for l in lines] == [
		("CA05N4HA", "Black Sesame Roll", 200.0, 4.0, "P90S6SR5", "2026-11-07"),
		("RC016", "Chocolate Chunk Cookie", 1200.0, 3.0, "P90S6SR5", "2026-11-07")]


def test_fetch_pdfs_reports_failed_downloads():
	def fetch(att):
		if att["filename"] == "bad.pdf":
			raise OSError("gmail down")
		return b"x"

	files, failed = eo.fetch_pdfs([{"filename": "a.pdf"}, {"filename": "bad.pdf"}], fetch)
	assert files == [("a.pdf", b"x")] and failed == ["bad.pdf"]
