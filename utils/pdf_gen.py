"""
Invoice & Quotation PDF Generator — Modern Design
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable, KeepTogether
)
from reportlab.lib.enums import TA_RIGHT, TA_LEFT, TA_CENTER
from datetime import datetime, timedelta
import io
import random
import string

# ── Colour palette ────────────────────────────────────────
INK      = colors.HexColor("#111827")   # near-black text
MUTED    = colors.HexColor("#6B7280")   # grey labels
ACCENT   = colors.HexColor("#2563EB")   # blue accent
ACCENT_L = colors.HexColor("#EFF6FF")   # light blue bg
RULE     = colors.HexColor("#E5E7EB")   # light rule
SUCCESS  = colors.HexColor("#059669")   # green total
WHITE    = colors.white
AMBER    = colors.HexColor("#F59E0B")   # quotation accent


def _ref(prefix="INV") -> str:
    year = datetime.now().year
    rand = ''.join(random.choices(string.digits, k=4))
    return f"{prefix}-{year}-{rand}"

# Alias untuk backward compat dengan handlers/invoice.py
def generate_invoice_number() -> str:
    return _ref("INV")


def generate_invoice_pdf(
    seller: dict,
    client: dict,
    items: list[dict],
    invoice_no: str = None,
    notes: str = "",
    tax_percent: float = 0.0,
    doc_type: str = "invoice",   # "invoice" or "quotation"
    valid_days: int = 14,        # quotation validity
) -> bytes:
    """
    seller / client / items — same schema as before.
    doc_type = "invoice"   → INV-XXXX header
    doc_type = "quotation" → QT-XXXX header, validity date
    """
    is_quote = (doc_type == "quotation")
    prefix   = "QT" if is_quote else "INV"
    if not invoice_no:
        invoice_no = _ref(prefix)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18*mm, rightMargin=18*mm,
        topMargin=14*mm,  bottomMargin=14*mm,
    )

    W = A4[0] - 36*mm   # usable width
    today_str   = datetime.now().strftime("%d %B %Y")
    due_str     = (datetime.now() + timedelta(days=valid_days)).strftime("%d %B %Y")

    # ── Shared style helpers ──────────────────────────────
    def S(name, **kw):
        defaults = dict(fontName="Helvetica", fontSize=9,
                        textColor=INK, leading=13)
        defaults.update(kw)
        return ParagraphStyle(name, **defaults)

    s_h1    = S("h1", fontSize=22, fontName="Helvetica-Bold", textColor=ACCENT)
    s_h1q   = S("h1q", fontSize=22, fontName="Helvetica-Bold", textColor=AMBER)
    s_sub   = S("sub", fontSize=9, textColor=MUTED)
    s_label = S("lbl", fontSize=7.5, fontName="Helvetica-Bold",
                textColor=MUTED, spaceAfter=1)
    s_val   = S("val", fontSize=9.5, fontName="Helvetica", textColor=INK, leading=14)
    s_bold  = S("bld", fontSize=9.5, fontName="Helvetica-Bold", textColor=INK)
    s_right = S("rt",  fontSize=9, alignment=TA_RIGHT)
    s_total = S("tot", fontSize=13, fontName="Helvetica-Bold",
                textColor=WHITE, alignment=TA_RIGHT)
    s_muted = S("mu",  fontSize=8, textColor=MUTED, alignment=TA_CENTER)
    s_note  = S("nt",  fontSize=8.5, textColor=MUTED, leading=13)

    story = []

    # ══════════════════════════════════════════════════════
    # HEADER — company left, doc info right
    # ══════════════════════════════════════════════════════
    head_title  = s_h1 if not is_quote else s_h1q
    doc_label   = "QUOTATION" if is_quote else "INVOICE"
    color_badge = AMBER if is_quote else ACCENT

    left_col = [
        [Paragraph(seller["name"], head_title)],
        [Spacer(1, 5)],
        [Paragraph(seller.get("email","") + ("  |  " + seller.get("phone","") if seller.get("phone") else ""), s_sub)],
        [Spacer(1, 4)],
        [Paragraph(seller.get("address",""), s_sub)],
    ]
    left_tbl = Table(left_col, colWidths=[W*0.52])
    left_tbl.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),0),
        ("BOTTOMPADDING",(0,0),(-1,-1),0),
    ]))

    right_rows = [
        [Paragraph(doc_label,
                   S("dl", fontSize=18, fontName="Helvetica-Bold",
                     textColor=color_badge, alignment=TA_RIGHT))],
        [Paragraph(invoice_no,
                   S("rn", fontSize=9, textColor=MUTED, alignment=TA_RIGHT))],
        [Spacer(1,4)],
        [Table([
            [Paragraph("Tarikh:", s_label),
             Paragraph(today_str, S("dv", fontSize=9, alignment=TA_RIGHT))],
            [Paragraph("Valid sehingga:" if is_quote else "Tarikh Bayar:",
                       s_label),
             Paragraph(due_str, S("dv2", fontSize=9, alignment=TA_RIGHT))],
        ], colWidths=[W*0.22, W*0.26],
           style=[
               ("ALIGN",(0,0),(-1,-1),"RIGHT"),
               ("LEFTPADDING",(0,0),(-1,-1),0),
               ("RIGHTPADDING",(0,0),(-1,-1),0),
               ("TOPPADDING",(0,0),(-1,-1),2),
               ("BOTTOMPADDING",(0,0),(-1,-1),2),
           ])],
    ]
    right_tbl = Table(right_rows, colWidths=[W*0.48])
    right_tbl.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("ALIGN",(0,0),(-1,-1),"RIGHT"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),2),
        ("BOTTOMPADDING",(0,0),(-1,-1),2),
    ]))

    header_row = Table([[left_tbl, right_tbl]], colWidths=[W*0.52, W*0.48])
    header_row.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),0),
        ("BOTTOMPADDING",(0,0),(-1,-1),0),
    ]))
    story.append(header_row)
    story.append(Spacer(1, 4*mm))
    story.append(HRFlowable(width="100%", thickness=1.5,
                             color=color_badge, spaceAfter=4*mm))

    # ══════════════════════════════════════════════════════
    # BILLED TO / FROM details
    # ══════════════════════════════════════════════════════
    from_lines = (
        f"<b>{seller['name']}</b><br/>"
        + (f"{seller.get('email','')}<br/>" if seller.get('email') else "")
        + (f"{seller.get('phone','')}<br/>" if seller.get('phone') else "")
        + (seller.get('address',''))
    )
    to_lines = (
        f"<b>{client['name']}</b><br/>"
        + (f"{client.get('email','')}<br/>" if client.get('email') else "")
        + (f"{client.get('phone','')}<br/>" if client.get('phone') else "")
        + (client.get('address','') if client.get('address') else "")
    )

    info_data = [
        [Paragraph("DARIPADA", s_label),   Paragraph("", s_label),
         Paragraph("KEPADA", s_label)],
        [Paragraph(from_lines, s_val),      Paragraph("", s_val),
         Paragraph(to_lines, s_val)],
    ]
    info_tbl = Table(info_data, colWidths=[W*0.44, W*0.06, W*0.50])
    info_tbl.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),2),
        ("BOTTOMPADDING",(0,0),(-1,-1),4),
        ("LINEBELOW",(0,1),(0,1),0.5,RULE),
        ("LINEBELOW",(2,1),(2,1),0.5,RULE),
    ]))
    story.append(info_tbl)
    story.append(Spacer(1, 5*mm))

    # ══════════════════════════════════════════════════════
    # ITEMS TABLE
    # ══════════════════════════════════════════════════════
    col_w = [W*0.50, W*0.12, W*0.19, W*0.19]

    hdr_style = S("th", fontSize=8, fontName="Helvetica-Bold",
                  textColor=WHITE, alignment=TA_LEFT)
    hdr_right = S("thr", fontSize=8, fontName="Helvetica-Bold",
                  textColor=WHITE, alignment=TA_RIGHT)

    rows = [[
        Paragraph("PENERANGAN / PERKHIDMATAN", hdr_style),
        Paragraph("QTY",    hdr_right),
        Paragraph("HARGA (RM)", hdr_right),
        Paragraph("JUMLAH (RM)", hdr_right),
    ]]

    subtotal = 0.0
    for item in items:
        qty   = float(item["qty"])
        price = float(item["unit_price"])
        total = qty * price
        subtotal += total
        qty_str = str(int(qty)) if qty == int(qty) else f"{qty:.1f}"
        rows.append([
            Paragraph(item["desc"], S("td", fontSize=9)),
            Paragraph(qty_str,       S("tdr", fontSize=9, alignment=TA_RIGHT)),
            Paragraph(f"{price:,.2f}", S("tdr2", fontSize=9, alignment=TA_RIGHT)),
            Paragraph(f"{total:,.2f}", S("tdr3", fontSize=9, alignment=TA_RIGHT)),
        ])

    tax_amount  = subtotal * (tax_percent / 100)
    grand_total = subtotal + tax_amount

    items_tbl = Table(rows, colWidths=col_w, repeatRows=1)

    row_styles = [
        # Header
        ("BACKGROUND",    (0,0),(-1,0), color_badge),
        ("TOPPADDING",    (0,0),(-1,0), 7),
        ("BOTTOMPADDING", (0,0),(-1,0), 7),
        ("LEFTPADDING",   (0,0),(-1,0), 8),
        ("RIGHTPADDING",  (0,0),(-1,0), 8),
        ("VALIGN",        (0,0),(-1,-1),"MIDDLE"),
        # Data
        ("FONTNAME",      (0,1),(-1,-1),"Helvetica"),
        ("FONTSIZE",      (0,1),(-1,-1), 9),
        ("LEFTPADDING",   (0,1),(-1,-1), 8),
        ("RIGHTPADDING",  (0,1),(-1,-1), 8),
        ("TOPPADDING",    (0,1),(-1,-1), 6),
        ("BOTTOMPADDING", (0,1),(-1,-1), 6),
        ("LINEBELOW",     (0,0),(-1,-1), 0.5, RULE),
    ]
    # Alternating rows
    for i in range(1, len(rows)):
        if i % 2 == 0:
            row_styles.append(("BACKGROUND",(0,i),(-1,i), ACCENT_L))

    items_tbl.setStyle(TableStyle(row_styles))
    story.append(items_tbl)
    story.append(Spacer(1, 4*mm))

    # ══════════════════════════════════════════════════════
    # SUMMARY — bank left, totals right
    # ══════════════════════════════════════════════════════
    bank_rows = [
        [Paragraph("MAKLUMAT PEMBAYARAN", S("bk", fontSize=7.5,
          fontName="Helvetica-Bold", textColor=color_badge))],
        [Spacer(1,3)],
        [Paragraph(
            f"<b>Bank:</b> {seller.get('bank_name','-')}<br/>"
            f"<b>No. Akaun:</b> {seller.get('bank_acc','-')}<br/>"
            f"<b>Nama:</b> {seller.get('bank_holder', seller['name'])}",
            S("bv", fontSize=9, leading=15)
        )],
    ]
    if is_quote:
        bank_rows += [
            [Spacer(1,4)],
            [Paragraph(
                f"⏳ Sebutharga ini sah sehingga <b>{due_str}</b>.<br/>"
                "Harga tertakluk kepada perubahan selepas tarikh tersebut.",
                S("qt", fontSize=8, textColor=MUTED, leading=12)
            )],
        ]

    bank_tbl = Table(bank_rows, colWidths=[W*0.47])
    bank_tbl.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),2),
        ("BOTTOMPADDING",(0,0),(-1,-1),2),
    ]))

    # Totals
    total_rows = [
        [Paragraph("Subtotal", s_right),
         Paragraph(f"RM {subtotal:,.2f}", s_bold)],
    ]
    if tax_percent > 0:
        total_rows.append([
            Paragraph(f"SST ({tax_percent:.0f}%)", s_right),
            Paragraph(f"RM {tax_amount:,.2f}", s_right),
        ])

    if total_rows:
        totals_mid = Table(total_rows, colWidths=[W*0.25, W*0.22])
        totals_mid.setStyle(TableStyle([
            ("ALIGN",(0,0),(-1,-1),"RIGHT"),
            ("TOPPADDING",(0,0),(-1,-1),3),
            ("BOTTOMPADDING",(0,0),(-1,-1),3),
            ("LEFTPADDING",(0,0),(-1,-1),0),
            ("RIGHTPADDING",(0,0),(-1,-1),0),
            ("LINEBELOW",(0,-1),(-1,-1),0.5,RULE),
        ]))
    else:
        totals_mid = Spacer(1,1)

    grand_data = [[
        Paragraph("JUMLAH KESELURUHAN", S("gl",fontSize=9,
          fontName="Helvetica-Bold",textColor=WHITE,alignment=TA_RIGHT)),
        Paragraph(f"RM {grand_total:,.2f}", S("gv",fontSize=13,
          fontName="Helvetica-Bold",textColor=WHITE,alignment=TA_RIGHT)),
    ]]
    grand_tbl = Table(grand_data, colWidths=[W*0.25, W*0.22])
    grand_tbl.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1), SUCCESS if not is_quote else AMBER),
        ("ALIGN",(0,0),(-1,-1),"RIGHT"),
        ("TOPPADDING",(0,0),(-1,-1),9),
        ("BOTTOMPADDING",(0,0),(-1,-1),9),
        ("LEFTPADDING",(0,0),(-1,-1),8),
        ("RIGHTPADDING",(0,0),(-1,-1),8),
        ("ROUNDEDCORNERS",[4,4,4,4]),
    ]))

    right_stack = Table(
        [[totals_mid],[Spacer(1,3*mm)],[grand_tbl]],
        colWidths=[W*0.47]
    )
    right_stack.setStyle(TableStyle([
        ("ALIGN",(0,0),(-1,-1),"RIGHT"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),0),
        ("BOTTOMPADDING",(0,0),(-1,-1),0),
    ]))

    summary = Table([[bank_tbl, right_stack]], colWidths=[W*0.53, W*0.47])
    summary.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),0),
        ("BOTTOMPADDING",(0,0),(-1,-1),0),
    ]))
    story.append(summary)

    # ══════════════════════════════════════════════════════
    # NOTES
    # ══════════════════════════════════════════════════════
    if notes:
        story.append(Spacer(1, 5*mm))
        note_tbl = Table(
            [[Paragraph(f"📝 <b>Nota:</b>  {notes}", s_note)]],
            colWidths=[W]
        )
        note_tbl.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,-1), colors.HexColor("#FFFBEB")),
            ("LEFTPADDING",(0,0),(-1,-1),10),
            ("RIGHTPADDING",(0,0),(-1,-1),10),
            ("TOPPADDING",(0,0),(-1,-1),8),
            ("BOTTOMPADDING",(0,0),(-1,-1),8),
            ("LINEBELOW",(0,0),(-1,-1),2, AMBER),
        ]))
        story.append(note_tbl)

    # ══════════════════════════════════════════════════════
    # FOOTER
    # ══════════════════════════════════════════════════════
    story.append(Spacer(1, 6*mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=RULE))
    story.append(Spacer(1, 2*mm))
    footer_txt = (
        f"{doc_label} ini dijana secara automatik  •  {seller['name']}  •  "
        "Terima kasih atas kepercayaan anda 🙏"
        if not is_quote else
        f"Sebutharga ini dijana oleh {seller['name']}  •  Sah {valid_days} hari  •  "
        "Hubungi kami untuk pengesahan 🙏"
    )
    story.append(Paragraph(footer_txt, s_muted))

    doc.build(story)
    buffer.seek(0)
    return buffer.read()


# ── Convenience wrapper ───────────────────────────────────

def generate_quotation_pdf(seller, client, items,
                           quotation_no=None, notes="",
                           tax_percent=0.0, valid_days=14) -> bytes:
    return generate_invoice_pdf(
        seller=seller, client=client, items=items,
        invoice_no=quotation_no, notes=notes,
        tax_percent=tax_percent,
        doc_type="quotation", valid_days=valid_days,
    )
