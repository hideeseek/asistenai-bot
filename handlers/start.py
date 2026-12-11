"""
/start handler — first impression bot
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database.db import create_user, get_user
from config import PLANS


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tg_user = update.effective_user

    # Simpan / update user dalam DB
    await create_user(
        user_id=tg_user.id,
        username=tg_user.username,
        full_name=tg_user.full_name,
    )

    user = await get_user(tg_user.id)
    plan = user["plan"] if user else "free"
    plan_emoji = {"free": "🆓", "basic": "⭐", "pro": "🔥"}.get(plan, "🆓")

    # Referral check (kalau ada ?start=ref_xxx)
    referral = ""
    if context.args:
        ref_code = context.args[0]
        referral = f"\n\n🎁 _Kau datang melalui referral: `{ref_code}`_"

    keyboard = [
        [
            InlineKeyboardButton("💬 Cuba AI Sekarang", switch_inline_query_current_chat="Tulis caption Instagram untuk "),
        ],
        [
            InlineKeyboardButton("📄 Generate Invoice", callback_data="start_invoice"),
            InlineKeyboardButton("💳 Upgrade Plan",     callback_data="subscribe"),
        ],
        [
            InlineKeyboardButton("📊 My Plan",   callback_data="myplan"),
            InlineKeyboardButton("❓ Help",       callback_data="help"),
        ],
    ]

    welcome_text = (
        f"👋 Assalamualaikum, *{tg_user.first_name}*!\n\n"
        f"Aku *AsistenAI* — AI Business Assistant kau.\n\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"🤖 *Apa yang aku boleh buat:*\n"
        f"📱 Caption & content social media\n"
        f"✉️ Email, proposal & follow-up\n"
        f"📄 Invoice PDF dalam 30 saat\n"
        f"💡 Copywriting & marketing copy\n"
        f"🛡️ Balas complaint customer\n\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"📋 Plan semasa: *{plan.upper()}* {plan_emoji}\n"
        f"💬 Quota: *{PLANS[plan]['quota']} requests/bulan*\n\n"
        f"👇 *Taip apa-apa untuk mula!*\n"
        f"_Contoh: 'Tulis caption raya untuk kedai baju aku'_{referral}"
    )

    await update.message.reply_text(
        welcome_text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def handle_start_invoice_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Redirect ke /invoice dari butang Start."""
    query = update.callback_query
    await query.answer()
    # Trigger invoice command
    from handlers.invoice import cmd_invoice
    # Create fake message context
    await cmd_invoice(update, context)
