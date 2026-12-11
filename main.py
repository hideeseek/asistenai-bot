"""
AsistenAI Bot — main entry point
FastAPI + python-telegram-bot v20 webhook mode
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN, WEBHOOK_URL, PLANS
from database.db import get_pool, reset_monthly_usage, get_user, create_user
from handlers.start import cmd_start
from handlers.ai import handle_ai_message, cmd_clear, cmd_myplan
from handlers.invoice import get_invoice_conversation_handler, cmd_quotation
from handlers.subscription import cmd_subscribe, handle_payment_callback_query
from payments.toyyibpay import handle_payment_callback

# ── Logging ───────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s │ %(levelname)s │ %(name)s │ %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("asistenai")
logging.getLogger("httpx").setLevel(logging.WARNING)

# ── Global refs ───────────────────────────────────────────
bot_app: Application | None = None
scheduler: AsyncIOScheduler | None = None


# ── Scheduler jobs ────────────────────────────────────────

async def job_reset_usage():
    """Run 1hb setiap bulan — reset semua user usage count."""
    log.info("🔄 Running monthly usage reset...")
    await reset_monthly_usage()
    log.info("✅ Monthly usage reset done.")


async def job_check_expired_subscriptions():
    """Run setiap hari — downgrade user yang subscription dah expire."""
    log.info("🔄 Checking expired subscriptions...")
    pool = await get_pool()
    async with pool.acquire() as conn:
        expired = await conn.fetch("""
            UPDATE users
            SET plan = 'free'
            WHERE plan != 'free'
              AND expires_at IS NOT NULL
              AND expires_at < NOW()
            RETURNING user_id, plan
        """)
    for row in expired:
        log.info(f"⬇️  User {row['user_id']} downgraded (subscription expired)")
        try:
            await bot_app.bot.send_message(
                chat_id=row["user_id"],
                text=(
                    "⚠️ *Subscription kau dah tamat tempoh.*\n\n"
                    "Plan kau sekarang: FREE (10 req/bulan)\n\n"
                    "Renew subscription dengan /subscribe untuk teruskan akses penuh! 🙏"
                ),
                parse_mode="Markdown",
            )
        except Exception:
            pass
    log.info(f"✅ Subscription check done. {len(expired)} expired.")


# ── Callback query router ─────────────────────────────────

async def route_callback(update: Update, context):
    """
    Central router untuk semua callback queries
    yang tidak di-handle oleh ConversationHandler.
    """
    query = update.callback_query
    data = query.data

    if data == "subscribe" or data.startswith("pay_"):
        if data == "subscribe":
            await query.answer()
            await cmd_subscribe(update, context)
        else:
            await handle_payment_callback_query(update, context)

    elif data == "myplan":
        await query.answer()
        await cmd_myplan(update, context)

    elif data == "help":
        await query.answer()
        await cmd_help(update, context)

    elif data == "start_invoice":
        await query.answer()
        # Hantar mesej baru supaya ConversationHandler pick up
        await query.message.reply_text(
            "Ketik /invoice untuk jana invoice PDF kau! 📄"
        )

    elif data.startswith("verify_"):
        from handlers.subscription import handle_verify_callback
        await handle_verify_callback(update, context)

    else:
        await query.answer("Unknown action.")


# ── /help command ─────────────────────────────────────────

async def cmd_help(update: Update, context):
    msg = update.message or update.callback_query.message
    await msg.reply_text(
        "🤖 *AsistenAI — Senarai Commands*\n\n"
        "━━━━━━━━━━━━━━━━\n"
        "💬 *AI Assistant*\n"
        "Taip apa-apa → AI akan balas\n"
        "/clear — Reset conversation history\n\n"
        "📄 *Dokumen*\n"
        "/invoice — Generate invoice PDF\n"
        "/quotation — Generate sebutharga PDF\n\n"
        "👤 *Akaun & Subscription*\n"
        "/myplan — Semak plan & quota\n"
        "/subscribe — Upgrade plan\n\n"
        "━━━━━━━━━━━━━━━━\n"
        "💡 *Tips guna bot ni:*\n"
        "• Terus taip apa yang kau nak\n"
        "• Contoh: _'Tulis caption Instagram untuk kedai kopi aku'_\n"
        "• Contoh: _'Buat email follow-up payment kepada client'_\n"
        "• Contoh: _'Generate proposal freelance web design RM3000'_\n\n"
        "❓ Masalah? Hubungi @KovakSupport",
        parse_mode="Markdown",
    )


# ── /status — health check untuk admin ───────────────────

async def cmd_status(update: Update, context):
    """Admin-only: semak health bot."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        user_count = await conn.fetchval("SELECT COUNT(*) FROM users")
        paid_count = await conn.fetchval(
            "SELECT COUNT(*) FROM users WHERE plan != 'free'"
        )
        revenue_month = await conn.fetchval("""
            SELECT COALESCE(SUM(amount), 0)
            FROM payments
            WHERE status = 'paid'
              AND created_at >= DATE_TRUNC('month', NOW())
        """)

    await update.message.reply_text(
        f"📊 *Bot Status*\n\n"
        f"👥 Total users: {user_count}\n"
        f"💎 Paid users: {paid_count}\n"
        f"💰 Revenue bulan ini: RM{revenue_month:.2f}\n"
        f"⏰ Server time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        parse_mode="Markdown",
    )


# ── Build Telegram application ────────────────────────────

def build_telegram_app() -> Application:
    app = Application.builder().token(BOT_TOKEN).updater(None).build()

    # Invoice ConversationHandler (priority — register DULU)
    app.add_handler(get_invoice_conversation_handler())

    # Commands
    app.add_handler(CommandHandler("start",     cmd_start))
    app.add_handler(CommandHandler("help",      cmd_help))
    app.add_handler(CommandHandler("subscribe", cmd_subscribe))
    app.add_handler(CommandHandler("myplan",    cmd_myplan))
    app.add_handler(CommandHandler("clear",     cmd_clear))
    app.add_handler(CommandHandler("status",    cmd_status))
    app.add_handler(CommandHandler("quotation", cmd_quotation))

    # Callback queries (semua yang tak di-handle ConversationHandler)
    app.add_handler(CallbackQueryHandler(route_callback))

    # AI messages — semua teks yang bukan command
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        handle_ai_message,
    ))

    return app


# ── FastAPI lifespan ──────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global bot_app, scheduler

    log.info("🚀 Starting AsistenAI Bot...")

    # Init DB pool
    await get_pool()
    log.info("✅ Database connected.")

    # Build + init Telegram app
    bot_app = build_telegram_app()
    await bot_app.initialize()
    await bot_app.start()

    # Set webhook
    webhook_target = f"{WEBHOOK_URL}/webhook"
    await bot_app.bot.set_webhook(
        url=webhook_target,
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )
    log.info(f"✅ Webhook set → {webhook_target}")

    # Bot info
    me = await bot_app.bot.get_me()
    log.info(f"🤖 Bot running as @{me.username}")

    # Scheduler
    scheduler = AsyncIOScheduler(timezone="Asia/Kuala_Lumpur")
    scheduler.add_job(
        job_reset_usage,
        trigger="cron",
        day=1, hour=0, minute=1,       # 1hb setiap bulan pukul 12:01am MYT
        id="monthly_reset",
    )
    scheduler.add_job(
        job_check_expired_subscriptions,
        trigger="cron",
        hour=1, minute=0,              # setiap hari pukul 1am MYT
        id="subscription_check",
    )
    scheduler.start()
    log.info("✅ Scheduler started.")

    yield  # ← app running

    # ── Shutdown ──────────────────────────────────────────
    log.info("🛑 Shutting down...")
    scheduler.shutdown(wait=False)
    await bot_app.stop()
    await bot_app.shutdown()
    log.info("✅ Clean shutdown.")


# ── FastAPI app ───────────────────────────────────────────

api = FastAPI(title="AsistenAI Bot", lifespan=lifespan)


# ── Telegram webhook endpoint ─────────────────────────────

@api.post("/webhook")
async def telegram_webhook(request: Request):
    try:
        data = await request.json()
        update = Update.de_json(data, bot_app.bot)
        await bot_app.process_update(update)
        return JSONResponse({"ok": True})
    except Exception as e:
        log.exception(f"Webhook error: {e}")
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── ToyyibPay payment callback ────────────────────────────

@api.post("/payment/callback")
async def payment_callback(request: Request):
    """
    ToyyibPay hantar POST ke sini bila payment selesai.
    Fields: billcode, order_id, transaction_id, msg, status_id
    status_id: '1' = success, '2' = pending, '3' = fail
    """
    try:
        form = await request.form()
        bill_code = form.get("billcode", "")
        status_id = form.get("status_id", "")
        order_id  = form.get("order_id", "")

        log.info(f"💳 Payment callback: bill={bill_code} status={status_id}")

        user_id = await handle_payment_callback(bill_code, status_id)

        if user_id:
            user = await get_user(user_id)
            plan = user["plan"] if user else "basic"
            plan_emoji = {"basic": "⭐", "pro": "🔥"}.get(plan, "⭐")

            await bot_app.bot.send_message(
                chat_id=user_id,
                text=(
                    f"🎉 *Payment Berjaya!*\n\n"
                    f"{plan_emoji} Plan kau sekarang: *{plan.upper()}*\n\n"
                    f"✅ Semua features dah unlock.\n"
                    f"Taip sesuatu untuk mula! 🚀"
                ),
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("📊 Semak Plan", callback_data="myplan")
                ]])
            )

        return JSONResponse({"status": "ok"})

    except Exception as e:
        log.exception(f"Payment callback error: {e}")
        return JSONResponse({"status": "error"}, status_code=500)


# ── ToyyibPay return URL (browser redirect selepas bayar) ─

@api.get("/payment/return")
async def payment_return(billcode: str = "", status_id: str = ""):
    """User dibawa ke sini selepas bayar — redirect ke Telegram."""
    if status_id == "1":
        msg = "✅ Payment berjaya! Balik ke Telegram untuk teruskan."
    else:
        msg = "⚠️ Payment tidak lengkap. Cuba semula dalam Telegram."

    return JSONResponse({
        "message": msg,
        "redirect": "https://t.me/AsistenAIBot",
        "status": "success" if status_id == "1" else "failed",
    })


# ── Health check ──────────────────────────────────────────

@api.get("/health")
async def health():
    return {
        "status": "ok",
        "bot": bot_app.bot.username if bot_app else None,
        "time": datetime.utcnow().isoformat(),
    }


@api.get("/")
async def root():
    return {"message": "AsistenAI Bot is running 🤖", "docs": "/docs"}


# ── Entrypoint ────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:api",
        host="0.0.0.0",
        port=8000,
        reload=False,          # jangan guna reload dalam production
        log_level="info",
    )
