"""
Invoice PDF Generator
Guna reportlab - 100% free library
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_RIGHT, TA_LEFT, TA_CENTER
from datetime import datetime
import io
import random
import string


# ── Warna brand ──────────────────────────────────────────
PRIMARY   = colors.HexColor("#1E3A5F")   # dark navy
ACCENT    = colors.HexColor("#2E86AB")   # blue
LIGHT_BG  = colors.HexColor("#F0F4F8")   # grey bg
TEXT_DARK = colors.HexColor("#1A1A2E")
TEXT_GREY = colors.HexColor("#6B7280")
WHITE     = colors.white
GREEN     = colors.HexColor("#10B981")


def generate_invoice_number() -> str:
    """INV-2026-XXXX"""
    year = datetime.now().year
    rand = ''.join(random.choices(string.digits, k=4))
    return f"INV-{year}-{rand}"


def generate_invoice_pdf(
    seller: dict,
    client: dict,
    items: list[dict],
    invoice_no: str = None,
    notes: str = "",
    tax_percent: float = 0.0,
) -> bytes:
    """
    seller = {
        "name": "Kovak Studio",
        "email": "kovak@email.com",
        "phone": "0123456789",
        "address": "Kuala Lumpur, Malaysia",
        "bank_name": "Maybank",
        "bank_acc": "1234567890",
        "bank_holder": "Kovak Bin Ahmad"
    }

    client = {
        "name": "Ahmad Freelance Sdn Bhd",
        "email": "client@email.com",
        "phone": "0198765432",
        "address": "Petaling Jaya, Selangor"
    }

    items = [
        {"desc": "Web Design", "qty": 1, "unit_price": 1500.00},
        {"desc": "Logo Design", "qty": 2, "unit_price": 300.00},
    ]
    """
    if not invoice_no:
        invoice_no = generate_invoice_number()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15*mm,
        rightMargin=15*mm,
        topMargin=12*mm,
        bottomMargin=12*mm,
    )

    # ── Styles ───────────────────────────────────────────
    styles = getSampleStyleSheet()

    s_title = ParagraphStyle(
        "title",
        fontSize=28,
        textColor=WHITE,
        fontName="Helvetica-Bold",
        spaceAfter=0,
    )
    s_inv_no = ParagraphStyle(
        "inv_no",
        fontSize=11,
        textColor=colors.HexColor("#B8D4F0"),
        fontName="Helvetica",
    )
    s_label = ParagraphStyle(
        "label",
        fontSize=8,
        textColor=TEXT_GREY,
        fontName="Helvetica-Bold",
        spaceBefore=6,
    )
    s_value = ParagraphStyle(
        "value",
        fontSize=10,
        textColor=TEXT_DARK,
        fontName="Helvetica",
        leading=14,
    )
    s_bold = ParagraphStyle(
        "bold",
        fontSize=10,
        textColor=TEXT_DARK,
        fontName="Helvetica-Bold",
    )
    s_right = ParagraphStyle(
        "right",
        fontSize=10,
        textColor=TEXT_DARK,
        fontName="Helvetica",
        alignment=TA_RIGHT,
    )
    s_total_label = ParagraphStyle(
        "total_label",
        fontSize=11,
        textColor=WHITE,
        fontName="Helvetica-Bold",
        alignment=TA_RIGHT,
    )
    s_total_val = ParagraphStyle(
        "total_val",
        fontSize=14,
        textColor=WHITE,
        fontName="Helvetica-Bold",
        alignment=TA_RIGHT,
    )
    s_notes = ParagraphStyle(
        "notes",
        fontSize=9,
        textColor=TEXT_GREY,
        fontName="Helvetica",
        leading=14,
    )
    s_footer = ParagraphStyle(
        "footer",
        fontSize=8,
        textColor=TEXT_GREY,
        fontName="Helvetica",
        alignment=TA_CENTER,
    )

    story = []
    W = A4[0] - 30*mm  # usable width

    # ── HEADER BANNER ────────────────────────────────────
    date_str    = datetime.now().strftime("%d %B %Y")
    due_str     = datetime.now().strftime("%d %B %Y")  # same day due (adjust if needed)

    header_data = [[
        Paragraph(f"<b>{seller['name']}</b>", s_title),
        Table(
            [
                [Paragraph("INVOICE", ParagraphStyle(
                    "inv", fontSize=22, textColor=ACCENT,
                    fontName="Helvetica-Bold", alignment=TA_RIGHT
                ))],
                [Paragraph(invoice_no, ParagraphStyle(
                    "ino", fontSize=11, textColor=colors.HexColor("#B8D4F0"),
                    fontName="Helvetica", alignment=TA_RIGHT
                ))],
                [Paragraph(f"Tarikh: {date_str}", ParagraphStyle(
                    "dt", fontSize=9, textColor=colors.HexColor("#B8D4F0"),
                    fontName="Helvetica", alignment=TA_RIGHT
                ))],
            ],
            colWidths=[W * 0.5],
        )
    ]]

    header_table = Table(header_data, colWidths=[W * 0.5, W * 0.5])
    header_table.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), PRIMARY),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING",   (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 14),
        ("ROUNDEDCORNERS", [4, 4, 4, 4]),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 6*mm))

    # ── FROM / TO ────────────────────────────────────────
    s_section_header = ParagraphStyle(
        "sh", fontSize=8, textColor=WHITE,
        fontName="Helvetica-Bold", alignment=TA_LEFT,
    )
    s_client_val = ParagraphStyle(
        "cv", fontSize=10, textColor=TEXT_DARK,
        fontName="Helvetica", leading=16,
    )

    from_cell = [
        [Paragraph("  DARI", s_section_header)],
        [Paragraph(
            f"<b>{seller['name']}</b><br/>"
            f"{seller.get('email','')}<br/>"
            f"{seller.get('phone','')}<br/>"
            f"{seller.get('address','')}",
            ParagraphStyle("fr", fontSize=9, textColor=TEXT_DARK,
                           fontName="Helvetica", leading=14,
                           leftPadding=4, spaceBefore=4)
        )],
    ]
    to_cell = [
        [Paragraph("  KEPADA", s_section_header)],
        [Paragraph(
            f"<b>{client['name']}</b><br/>"
            f"{client.get('email','')}<br/>"
            f"{client.get('phone','')}<br/>"
            f"{client.get('address','')}",
            ParagraphStyle("to", fontSize=9, textColor=TEXT_DARK,
                           fontName="Helvetica", leading=14,
                           leftPadding=4, spaceBefore=4)
        )],
    ]

    from_tbl = Table(from_cell, colWidths=[(W/2) - 3*mm])
    from_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("BACKGROUND", (0, 1), (-1, -1), LIGHT_BG),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("ROUNDEDCORNERS", [3, 3, 3, 3]),
    ]))

    to_tbl = Table(to_cell, colWidths=[(W/2) - 3*mm])
    to_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("BACKGROUND", (0, 1), (-1, -1), LIGHT_BG),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("ROUNDEDCORNERS", [3, 3, 3, 3]),
    ]))

    addr_row = Table([[from_tbl, to_tbl]], colWidths=[W/2, W/2])
    addr_row.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(addr_row)
    story.append(Spacer(1, 6*mm))

    # ── ITEMS TABLE ──────────────────────────────────────
    col_w = [W * 0.50, W * 0.12, W * 0.19, W * 0.19]

    item_header = ["PENERANGAN", "QTY", "HARGA UNIT (RM)", "JUMLAH (RM)"]

    rows = [item_header]
    subtotal = 0.0

    for item in items:
        qty   = float(item["qty"])
        price = float(item["unit_price"])
        total = qty * price
        subtotal += total
        rows.append([
            item["desc"],
            str(int(qty)) if qty == int(qty) else f"{qty:.1f}",
            f"{price:,.2f}",
            f"{total:,.2f}",
        ])

    tax_amount = subtotal * (tax_percent / 100)
    grand_total = subtotal + tax_amount

    items_table = Table(rows, colWidths=col_w, repeatRows=1)
    items_table.setStyle(TableStyle([
        # Header row
        ("BACKGROUND",    (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR",     (0, 0), (-1, 0), WHITE),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, 0), 8),
        ("TOPPADDING",    (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ("ALIGN",         (1, 0), (-1, 0), "CENTER"),

        # Data rows
        ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 1), (-1, -1), 9),
        ("TOPPADDING",    (0, 1), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 7),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("ALIGN",         (1, 1), (-1, -1), "RIGHT"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),

        # Alternating rows
        *[("BACKGROUND", (0, i), (-1, i), LIGHT_BG if i % 2 == 0 else WHITE)
          for i in range(1, len(rows))],

        # Border
        ("LINEBELOW",     (0, 0), (-1, 0), 0, PRIMARY),
        ("LINEBELOW",     (0, -1), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
        ("BOX",           (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 4*mm))

    # ── SUMMARY + BANK ───────────────────────────────────
    # Bank info (left), Totals (right)
    bank_lines = [
        [Paragraph("💳 MAKLUMAT PEMBAYARAN", ParagraphStyle(
            "bk", fontSize=8, textColor=WHITE, fontName="Helvetica-Bold"
        ))],
        [Paragraph(
            f"<b>Bank:</b> {seller.get('bank_name', '-')}<br/>"
            f"<b>No. Akaun:</b> {seller.get('bank_acc', '-')}<br/>"
            f"<b>Nama:</b> {seller.get('bank_holder', seller['name'])}",
            ParagraphStyle("bv", fontSize=9, textColor=TEXT_DARK,
                           fontName="Helvetica", leading=16, spaceBefore=4)
        )],
    ]
    bank_tbl = Table(bank_lines, colWidths=[W * 0.46])
    bank_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("BACKGROUND", (0, 1), (-1, -1), LIGHT_BG),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING",   (0, 0), (-1, -1), 10),
        ("ROUNDEDCORNERS", [3, 3, 3, 3]),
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

    totals_tbl = Table(total_rows, colWidths=[W * 0.26, W * 0.20])
    totals_tbl.setStyle(TableStyle([
        ("ALIGN",         (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME",      (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
    ]))

    grand_data = [[
        Paragraph("JUMLAH KESELURUHAN", s_total_label),
        Paragraph(f"RM {grand_total:,.2f}", s_total_val),
    ]]
    grand_tbl = Table(grand_data, colWidths=[W * 0.26, W * 0.20])
    grand_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), PRIMARY),
        ("ALIGN",         (0, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING",    (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("ROUNDEDCORNERS", [3, 3, 3, 3]),
    ]))

    right_col = Table(
        [[totals_tbl], [Spacer(1, 2*mm)], [grand_tbl]],
        colWidths=[W * 0.46]
    )
    right_col.setStyle(TableStyle([
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("ALIGN",         (0, 0), (-1, -1), "RIGHT"),
    ]))

    summary_row = Table(
        [[bank_tbl, right_col]],
        colWidths=[W * 0.50, W * 0.50]
    )
    summary_row.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(summary_row)

    # ── NOTES ────────────────────────────────────────────
    if notes:
        story.append(Spacer(1, 5*mm))
        note_data = [[
            Paragraph(f"📝 <b>Nota:</b> {notes}", s_notes)
        ]]
        note_tbl = Table(note_data, colWidths=[W])
        note_tbl.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), colors.HexColor("#FFFBEB")),
            ("LEFTPADDING",   (0, 0), (-1, -1), 10),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 10),
            ("TOPPADDING",    (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LINEBELOW",     (0, 0), (-1, -1), 1, colors.HexColor("#F59E0B")),
        ]))
        story.append(note_tbl)

    # ── FOOTER ───────────────────────────────────────────
    story.append(Spacer(1, 6*mm))
    story.append(HRFlowable(width="100%", thickness=0.5,
                             color=colors.HexColor("#D1D5DB")))
    story.append(Spacer(1, 2*mm))
    story.append(Paragraph(
        f"Invoice ini dijana secara automatik • {seller['name']} • "
        f"Terima kasih atas kepercayaan anda 🙏",
        s_footer
    ))

    # ── BUILD ─────────────────────────────────────────────
    doc.build(story)
    buffer.seek(0)
    return buffer.read()
