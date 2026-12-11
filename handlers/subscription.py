"""
Subscription handler — plan management & payment flow
"""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database.db import get_user
from payments.toyyibpay import create_bill, get_payment_url, verify_payment
from config import PLANS

log = logging.getLogger("asistenai.subscription")


# ── /subscribe ────────────────────────────────────────────

async def cmd_subscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tunjuk pilihan plan kepada user."""
    # Support both message command and callback query
    if update.callback_query:
        msg = update.callback_query.message
        user = update.effective_user
        edit = True
    else:
        msg = update.message
        user = update.effective_user
        edit = False

    # Semak plan semasa
    db_user = await get_user(user.id)
    current_plan = db_user["plan"] if db_user else "free"
    expires_at   = db_user.get("expires_at") if db_user else None

    expire_text = ""
    if expires_at and current_plan != "free":
        expire_text = f"\n📅 Aktif sehingga: *{expires_at.strftime('%d %b %Y')}*"

    keyboard = [
        [InlineKeyboardButton(
            "⭐ Basic — RM19/bulan",
            callback_data="pay_basic"
        )],
        [InlineKeyboardButton(
            "🔥 Pro — RM39/bulan (UNLIMITED)",
            callback_data="pay_pro"
        )],
        [InlineKeyboardButton("🔙 Back", callback_data="myplan")],
    ]

    text = (
        f"💳 *Pilih Plan Subscription*\n\n"
        f"Plan semasa kau: *{current_plan.upper()}*{expire_text}\n\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"⭐ *Basic — RM19/bulan*\n"
        f"• 100 AI requests/bulan\n"
        f"• Invoice PDF generator\n"
        f"• Llama 3.1 8B model\n"
        f"• Memory context\n\n"
        f"🔥 *Pro — RM39/bulan*\n"
        f"• ♾️ Unlimited AI requests\n"
        f"• Invoice PDF generator\n"
        f"• Llama 3.3 70B — terpintar\n"
        f"• Memory context\n"
        f"• Priority support\n\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"🏦 Bayar via FPX / Online Banking\n"
        f"🔒 Selamat & diproses oleh ToyyibPay"
    )

    if edit and update.callback_query:
        await update.callback_query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
    else:
        await msg.reply_text(
            text,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


# ── Handle pay_basic / pay_pro callback ───────────────────

async def handle_payment_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Generate ToyyibPay bill dan hantar link kepada user."""
    query = update.callback_query
    await query.answer("⏳ Menjana bil...")

    plan   = query.data.replace("pay_", "")   # "basic" atau "pro"
    amount = float(PLANS[plan]["price"])
    tg_user = update.effective_user

    if plan not in ("basic", "pro"):
        await query.edit_message_text("❌ Plan tidak sah.")
        return

    # Cipta bill
    bill_code = await create_bill(
        user_id=tg_user.id,
        plan=plan,
        amount=amount,
        user_name=tg_user.full_name or tg_user.username or "Pelanggan",
    )

    if not bill_code:
        await query.edit_message_text(
            "❌ Gagal jana bil. Cuba semula dalam beberapa saat.\n\n"
            "/subscribe untuk cuba lagi."
        )
        return

    pay_url = get_payment_url(bill_code)
    plan_emoji = "⭐" if plan == "basic" else "🔥"

    keyboard = [
        [InlineKeyboardButton(f"💳 Bayar RM{amount:.0f} Sekarang", url=pay_url)],
        [InlineKeyboardButton("✅ Dah Bayar? Semak", callback_data=f"verify_{bill_code}")],
        [InlineKeyboardButton("🔙 Tukar Plan", callback_data="subscribe")],
    ]

    await query.edit_message_text(
        f"{plan_emoji} *Plan {plan.capitalize()} — RM{amount:.0f}/bulan*\n\n"
        f"✅ Bil berjaya dijana!\n\n"
        f"📋 *Butiran Pembayaran:*\n"
        f"• Plan: {plan.capitalize()}\n"
        f"• Jumlah: RM{amount:.2f}\n"
        f"• Kaedah: FPX / Online Banking\n\n"
        f"👇 Klik butang di bawah untuk bayar.\n"
        f"_Subscription aktif serta-merta selepas bayar!_",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )
    log.info(f"💳 Payment link sent: user={tg_user.id} plan={plan} bill={bill_code}")


# ── Verify payment callback (manual check) ────────────────

async def handle_verify_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    User tekan 'Dah Bayar? Semak' — verify status dari ToyyibPay API.
    Format callback_data: verify_<bill_code>
    """
    query = update.callback_query
    await query.answer("⏳ Menyemak...")

    bill_code = query.data.replace("verify_", "")
    result    = await verify_payment(bill_code)

    if result and result.get("status") == "1":
        # Proses payment kalau belum
        from payments.toyyibpay import handle_payment_callback
        user_id = await handle_payment_callback(bill_code, "1")

        if user_id:
            user    = await get_user(user_id)
            plan    = user["plan"] if user else "unknown"
            expires = user.get("expires_at") if user else None
            exp_str = expires.strftime("%d %b %Y") if expires else "-"

            await query.edit_message_text(
                f"🎉 *Payment Disahkan!*\n\n"
                f"✅ Plan: *{plan.upper()}*\n"
                f"📅 Aktif sehingga: *{exp_str}*\n\n"
                f"Taip apa-apa untuk mula menggunakan bot! 🚀",
                parse_mode="Markdown",
            )
        else:
            # Already processed
            db_user = await get_user(update.effective_user.id)
            plan    = db_user["plan"] if db_user else "unknown"
            await query.edit_message_text(
                f"✅ Payment sudah diproses.\n"
                f"Plan semasa: *{plan.upper()}*\n\n"
                f"Taip apa-apa untuk mula!",
                parse_mode="Markdown",
            )
    elif result and result.get("status") in ("2", None):
        await query.answer("⏳ Payment masih pending. Cuba bayar dulu!", show_alert=True)
    else:
        await query.answer(
            "❌ Payment belum diterima. Cuba bayar atau hubungi support.",
            show_alert=True
        )
