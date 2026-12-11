"""
Invoice handler — conversation flow dalam Telegram
User boleh generate invoice PDF terus dalam bot
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes, ConversationHandler, CommandHandler,
    MessageHandler, CallbackQueryHandler, filters
)
from utils.pdf_gen import generate_invoice_pdf, generate_invoice_number
from utils.rate_limiter import check_quota
from database.db import get_pool
import json

# ── Conversation states ───────────────────────────────────
(
    SETUP_CHECK,
    GET_COMPANY_NAME,
    GET_COMPANY_EMAIL,
    GET_COMPANY_PHONE,
    GET_COMPANY_ADDRESS,
    GET_BANK_NAME,
    GET_BANK_ACC,
    GET_BANK_HOLDER,
    GET_CLIENT_NAME,
    GET_CLIENT_EMAIL,
    GET_CLIENT_PHONE,
    GET_ITEM_DESC,
    GET_ITEM_QTY,
    GET_ITEM_PRICE,
    GET_MORE_ITEMS,
    GET_NOTES,
    CONFIRM,
) = range(17)


# ── Helper: simpan & ambil seller profile ─────────────────

async def get_seller_profile(user_id: int) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT seller_profile FROM users WHERE user_id=$1", user_id
        )
        if row and row["seller_profile"]:
            return json.loads(row["seller_profile"])
        return None


async def save_seller_profile(user_id: int, profile: dict):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET seller_profile=$1 WHERE user_id=$2",
            json.dumps(profile), user_id
        )


# ── Entry point ───────────────────────────────────────────

async def cmd_quotation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Entry point untuk /quotation — sama flow dengan invoice tapi doc_type=quotation"""
    context.user_data["doc_type"] = "quotation"
    return await cmd_invoice(update, context)


async def cmd_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    # Plan check — invoice feature untuk paid users
    pool = await get_pool()
    async with pool.acquire() as conn:
        user = await conn.fetchrow(
            "SELECT plan FROM users WHERE user_id=$1", user_id
        )

    if not user or user["plan"] == "free":
        keyboard = [[InlineKeyboardButton(
            "🔼 Upgrade Plan", callback_data="subscribe"
        )]]
        await update.message.reply_text(
            "❌ *Invoice Generator* adalah feature untuk plan *Basic* dan *Pro*.\n\n"
            "Upgrade sekarang bermula dari *RM19/bulan* sahaja!",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return ConversationHandler.END

    # Check sama ada ada saved profile
    seller = await get_seller_profile(user_id)
    context.user_data["items"] = []
    if "doc_type" not in context.user_data:
        context.user_data["doc_type"] = "invoice"

    if seller:
        context.user_data["seller"] = seller
        doc_label = "Quotation" if context.user_data.get("doc_type") == "quotation" else "Invoice"
        keyboard = [
            [InlineKeyboardButton("✅ Ya, guna profile ni", callback_data="use_profile")],
            [InlineKeyboardButton("✏️ Update profile", callback_data="update_profile")],
        ]
        await update.message.reply_text(
            f"📋 *Profile syarikat tersimpan:*\n\n"
            f"🏢 *{seller['name']}*\n"
            f"📧 {seller.get('email', '-')}\n"
            f"📞 {seller.get('phone', '-')}\n"
            f"🏦 {seller.get('bank_name', '-')} — {seller.get('bank_acc', '-')}\n\n"
            f"Nak guna profile ni?",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return SETUP_CHECK
    else:
        await update.message.reply_text(
            "📄 *Invoice Generator*\n\n"
            "Jom setup profile syarikat kau sekali je — lepas ni auto.\n\n"
            "1️⃣ Nama syarikat / nama kau:",
            parse_mode="Markdown"
        )
        return GET_COMPANY_NAME


async def setup_check_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "use_profile":
        await query.edit_message_text(
            "✅ Okay! Sekarang, siapa *nama client* kau?",
            parse_mode="Markdown"
        )
        return GET_CLIENT_NAME
    else:
        await query.edit_message_text(
            "✏️ Okay, update profile.\n\n1️⃣ Nama syarikat / nama kau:",
            parse_mode="Markdown"
        )
        context.user_data["seller"] = {}
        return GET_COMPANY_NAME


# ── Seller profile setup ──────────────────────────────────

async def get_company_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.setdefault("seller", {})
    context.user_data["seller"]["name"] = update.message.text.strip()
    await update.message.reply_text("2️⃣ Email syarikat (atau taip `-` kalau takde):")
    return GET_COMPANY_EMAIL


async def get_company_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    val = update.message.text.strip()
    context.user_data["seller"]["email"] = "" if val == "-" else val
    await update.message.reply_text("3️⃣ No. telefon (atau taip `-`):")
    return GET_COMPANY_PHONE


async def get_company_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    val = update.message.text.strip()
    context.user_data["seller"]["phone"] = "" if val == "-" else val
    await update.message.reply_text("4️⃣ Alamat syarikat (atau taip `-`):")
    return GET_COMPANY_ADDRESS


async def get_company_address(update: Update, context: ContextTypes.DEFAULT_TYPE):
    val = update.message.text.strip()
    context.user_data["seller"]["address"] = "" if val == "-" else val
    await update.message.reply_text("5️⃣ Nama bank kau (cth: Maybank, CIMB, RHB):")
    return GET_BANK_NAME


async def get_bank_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["seller"]["bank_name"] = update.message.text.strip()
    await update.message.reply_text("6️⃣ No. akaun bank:")
    return GET_BANK_ACC


async def get_bank_acc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["seller"]["bank_acc"] = update.message.text.strip()
    await update.message.reply_text("7️⃣ Nama pemegang akaun:")
    return GET_BANK_HOLDER


async def get_bank_holder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["seller"]["bank_holder"] = update.message.text.strip()

    # Save profile
    seller = context.user_data["seller"]
    await save_seller_profile(update.effective_user.id, seller)

    await update.message.reply_text(
        f"✅ *Profile tersimpan!*\n\n"
        f"Sekarang, siapa *nama client* kau?",
        parse_mode="Markdown"
    )
    context.user_data["client"] = {}
    return GET_CLIENT_NAME


# ── Client info ───────────────────────────────────────────

async def get_client_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.setdefault("client", {})
    context.user_data["client"]["name"] = update.message.text.strip()
    await update.message.reply_text(
        "📧 Email client (atau taip `-`):"
    )
    return GET_CLIENT_EMAIL


async def get_client_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    val = update.message.text.strip()
    context.user_data["client"]["email"] = "" if val == "-" else val
    await update.message.reply_text("📞 No. telefon client (atau taip `-`):")
    return GET_CLIENT_PHONE


async def get_client_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    val = update.message.text.strip()
    context.user_data["client"]["phone"] = "" if val == "-" else val

    await update.message.reply_text(
        "📝 *Item pertama:*\n\n"
        "Apa nama perkhidmatan / produk?\n"
        "_(cth: Web Design, Logo, Copywriting)_",
        parse_mode="Markdown"
    )
    return GET_ITEM_DESC


# ── Items ─────────────────────────────────────────────────

async def get_item_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["current_item"] = {"desc": update.message.text.strip()}
    await update.message.reply_text("🔢 Berapa quantity? (cth: 1, 2, 5):")
    return GET_ITEM_QTY


async def get_item_qty(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        qty = float(update.message.text.strip().replace(",", ""))
        if qty <= 0:
            raise ValueError
        context.user_data["current_item"]["qty"] = qty
        await update.message.reply_text("💰 Harga seunit dalam RM? (cth: 500 atau 1500.50):")
        return GET_ITEM_PRICE
    except ValueError:
        await update.message.reply_text("❌ Quantity tak sah. Cuba lagi (cth: 1 atau 2.5):")
        return GET_ITEM_QTY


async def get_item_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price = float(update.message.text.strip().replace(",", "").replace("RM", "").strip())
        if price < 0:
            raise ValueError
        context.user_data["current_item"]["unit_price"] = price

        # Tambah ke list
        context.user_data["items"].append(context.user_data["current_item"])
        item = context.user_data["current_item"]
        total = item["qty"] * price

        # Running total
        all_items = context.user_data["items"]
        grand = sum(i["qty"] * i["unit_price"] for i in all_items)

        keyboard = [
            [InlineKeyboardButton("➕ Tambah item lagi", callback_data="add_item")],
            [InlineKeyboardButton("✅ Dah siap, generate!", callback_data="done_items")],
        ]
        await update.message.reply_text(
            f"✅ Item ditambah!\n\n"
            f"*{item['desc']}* × {item['qty']:.0f} = RM {total:,.2f}\n\n"
            f"📊 *Jumlah setakat ni: RM {grand:,.2f}*\n\n"
            f"Ada item lain?",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return GET_MORE_ITEMS
    except ValueError:
        await update.message.reply_text("❌ Harga tak sah. Cuba lagi (cth: 1500 atau 299.90):")
        return GET_ITEM_PRICE


async def handle_more_items(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "add_item":
        await query.edit_message_text(
            "📝 Nama item seterusnya:",
        )
        return GET_ITEM_DESC
    else:
        await query.edit_message_text(
            "📌 Ada nota tambahan untuk client?\n"
            "_(cth: Sila bayar dalam 7 hari, atau taip `-`)_",
        )
        return GET_NOTES


async def get_notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    val = update.message.text.strip()
    context.user_data["notes"] = "" if val == "-" else val

    # Preview
    items = context.user_data["items"]
    items_text = "\n".join(
        f"  • {i['desc']} × {i['qty']:.0f} — RM {i['qty']*i['unit_price']:,.2f}"
        for i in items
    )
    grand = sum(i["qty"] * i["unit_price"] for i in items)
    seller = context.user_data["seller"]
    client = context.user_data["client"]

    keyboard = [
        [InlineKeyboardButton("✅ Generate PDF!", callback_data="confirm_invoice")],
        [InlineKeyboardButton("❌ Cancel", callback_data="cancel_invoice")],
    ]
    await update.message.reply_text(
        f"📄 *Preview Invoice:*\n\n"
        f"🏢 *Dari:* {seller['name']}\n"
        f"👤 *Kepada:* {client['name']}\n\n"
        f"*Items:*\n{items_text}\n\n"
        f"💰 *JUMLAH: RM {grand:,.2f}*\n\n"
        f"{'📌 Nota: ' + context.user_data['notes'] if context.user_data['notes'] else ''}\n\n"
        f"Nak generate PDF?",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CONFIRM


async def confirm_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "cancel_invoice":
        await query.edit_message_text("❌ Invoice dibatalkan.")
        return ConversationHandler.END

    await query.edit_message_text("⏳ Menjana invoice PDF...")

    try:
        doc_type = context.user_data.get("doc_type", "invoice")
        is_quote = (doc_type == "quotation")
        prefix   = "QT" if is_quote else "INV"
        invoice_no = generate_invoice_number().replace("INV", prefix)
        doc_label  = "Quotation" if is_quote else "Invoice"

        pdf_bytes = generate_invoice_pdf(
            seller=context.user_data["seller"],
            client=context.user_data["client"],
            items=context.user_data["items"],
            invoice_no=invoice_no,
            notes=context.user_data.get("notes", ""),
            doc_type=doc_type,
        )

        # Hantar PDF
        import io
        total = sum(i['qty']*i['unit_price'] for i in context.user_data['items'])
        await query.message.reply_document(
            document=io.BytesIO(pdf_bytes),
            filename=f"{invoice_no}.pdf",
            caption=(
                f"✅ *{doc_label} Berjaya Dijana!*\n\n"
                f"📄 No. {doc_label}: `{invoice_no}`\n"
                f"💰 Jumlah: *RM {total:,.2f}*\n\n"
                f"Hantar terus kepada client kau! 🚀"
            ),
            parse_mode="Markdown"
        )

        # Save ke DB
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO invoices (user_id, invoice_no, client_name, items, total)
                VALUES ($1, $2, $3, $4, $5)
            """,
                update.effective_user.id,
                invoice_no,
                context.user_data["client"]["name"],
                json.dumps(context.user_data["items"]),
                sum(i["qty"] * i["unit_price"] for i in context.user_data["items"])
            )

    except Exception as e:
        await query.message.reply_text(f"❌ Ralat: {str(e)}")

    context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Invoice dibatalkan.")
    context.user_data.clear()
    return ConversationHandler.END


# ── ConversationHandler builder ───────────────────────────

def get_invoice_conversation_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[CommandHandler("invoice", cmd_invoice)],
        states={
            SETUP_CHECK:       [CallbackQueryHandler(setup_check_callback, pattern="^(use_profile|update_profile)$")],
            GET_COMPANY_NAME:  [MessageHandler(filters.TEXT & ~filters.COMMAND, get_company_name)],
            GET_COMPANY_EMAIL: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_company_email)],
            GET_COMPANY_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_company_phone)],
            GET_COMPANY_ADDRESS:[MessageHandler(filters.TEXT & ~filters.COMMAND, get_company_address)],
            GET_BANK_NAME:     [MessageHandler(filters.TEXT & ~filters.COMMAND, get_bank_name)],
            GET_BANK_ACC:      [MessageHandler(filters.TEXT & ~filters.COMMAND, get_bank_acc)],
            GET_BANK_HOLDER:   [MessageHandler(filters.TEXT & ~filters.COMMAND, get_bank_holder)],
            GET_CLIENT_NAME:   [MessageHandler(filters.TEXT & ~filters.COMMAND, get_client_name)],
            GET_CLIENT_EMAIL:  [MessageHandler(filters.TEXT & ~filters.COMMAND, get_client_email)],
            GET_CLIENT_PHONE:  [MessageHandler(filters.TEXT & ~filters.COMMAND, get_client_phone)],
            GET_ITEM_DESC:     [MessageHandler(filters.TEXT & ~filters.COMMAND, get_item_desc)],
            GET_ITEM_QTY:      [MessageHandler(filters.TEXT & ~filters.COMMAND, get_item_qty)],
            GET_ITEM_PRICE:    [MessageHandler(filters.TEXT & ~filters.COMMAND, get_item_price)],
            GET_MORE_ITEMS:    [CallbackQueryHandler(handle_more_items, pattern="^(add_item|done_items)$")],
            GET_NOTES:         [MessageHandler(filters.TEXT & ~filters.COMMAND, get_notes)],
            CONFIRM:           [CallbackQueryHandler(confirm_invoice, pattern="^(confirm_invoice|cancel_invoice)$")],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_user=True,
        per_chat=True,
    )
