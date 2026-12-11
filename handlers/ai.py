"""
AI Handler — guna Groq API (FREE tier)
Model: llama-3.3-70b-versatile
Speed: ~500 tokens/sec — laju dari OpenAI GPT-4o
Cost: RM0 (free tier: 14,400 req/day, 30 req/min)
"""

from openai import AsyncOpenAI          # Groq compatible dengan OpenAI SDK
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database.db import get_user, increment_usage
from utils.rate_limiter import check_quota
from config import GROQ_API_KEY, PLANS

# ── Groq client ───────────────────────────────────────────
groq = AsyncOpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1",
)

# ── Model config ──────────────────────────────────────────
# llama-3.3-70b-versatile  → paling smart, guna untuk Pro
# llama-3.1-8b-instant     → laju gila, guna untuk Free/Basic
MODEL_PRO  = "openai/gpt-oss-120b"   # biggest model untuk Pro users
MODEL_FREE = "openai/gpt-oss-20b"    # faster model untuk Free/Basic

# ── System prompt ─────────────────────────────────────────
SYSTEM_PROMPT = """
Kau adalah AI Business Assistant untuk freelancer dan business owner Malaysia.
Nama kau: AsistenAI

Bahasa: Jawab dalam bahasa yang user guna (Melayu atau English).
Kalau mix BM+BI (Manglish), kau pun boleh mix.

Fokus utama kau:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📱 SOCIAL MEDIA
• Caption Instagram, TikTok, Facebook
• Hashtag strategy
• Idea content untuk 1 minggu
• Hook yang viral

✉️ KOMUNIKASI BISNES
• Email profesional kepada client
• Proposal freelance yang meyakinkan
• Balas complaint customer dengan sopan
• Follow-up payment yang tak awkward

💡 MARKETING & COPYWRITING
• Tagline produk
• Deskripsi produk untuk Shopee/Lazada
• Skrip video TikTok/Reels
• Iklan Facebook/Instagram

📊 BISNES TOOLS
• Template perjanjian freelance ringkas
• Cara pricing servis kau
• Cara pitch kepada client baru
• Tips grow bisnes online

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Style jawapan:
- Terus kepada isi, tak perlu banyak intro
- Pakai format yang senang baca (bullet, numbering)
- Praktikal — bagi contoh konkrit
- Kalau kau generate copy/caption, terus bagi teks siap pakai
- Kalau perlu info tambahan untuk bantu lebih baik, tanya 1 soalan je
"""

# ── Context memory (simple, per-user, in-memory) ──────────
# Note: cleared bila bot restart. For persistence, save ke DB.
_conversations: dict[int, list[dict]] = {}
MAX_HISTORY = 6  # last 6 exchanges


def _get_history(user_id: int) -> list[dict]:
    return _conversations.get(user_id, [])


def _add_to_history(user_id: int, role: str, content: str):
    if user_id not in _conversations:
        _conversations[user_id] = []
    _conversations[user_id].append({"role": role, "content": content})
    # Keep only last MAX_HISTORY messages
    if len(_conversations[user_id]) > MAX_HISTORY * 2:
        _conversations[user_id] = _conversations[user_id][-MAX_HISTORY * 2:]


def _clear_history(user_id: int):
    _conversations.pop(user_id, None)


# ── Main handler ──────────────────────────────────────────

async def handle_ai_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id  = update.effective_user.id
    user_msg = update.message.text.strip()

    # ── 1. Check quota ────────────────────────────────────
    can_proceed, quota_msg = await check_quota(user_id)
    if not can_proceed:
        keyboard = [[InlineKeyboardButton("🔼 Upgrade Plan", callback_data="subscribe")]]
        await update.message.reply_text(
            quota_msg,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    # ── 2. Get user plan → pilih model ───────────────────
    user  = await get_user(user_id)
    plan  = user["plan"] if user else "free"
    model = MODEL_PRO if plan == "pro" else MODEL_FREE

    # ── 3. Build messages dengan history ─────────────────
    history  = _get_history(user_id)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += history
    messages.append({"role": "user", "content": user_msg})

    # ── 4. Typing indicator + call Groq ──────────────────
    await update.message.chat.send_action("typing")
    thinking = await update.message.reply_text("⏳")

    try:
        response = await groq.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=1024,
            temperature=0.75,
        )
        reply = response.choices[0].message.content

        # ── 5. Update history ─────────────────────────────
        _add_to_history(user_id, "user",      user_msg)
        _add_to_history(user_id, "assistant", reply)

        # ── 6. Increment usage ────────────────────────────
        await increment_usage(user_id)

        # ── 7. Quota footer ───────────────────────────────
        quota_total = PLANS[plan]["quota"]
        used        = (user["usage_count"] or 0) + 1
        remaining   = max(0, quota_total - used)

        model_tag   = "🧠 Pro (GPT-OSS 120B)" if plan == "pro" else "⚡ GPT-OSS 20B"

        footer = (
            f"\n\n`━━━━━━━━━━━━━━━━`\n"
            f"{model_tag} · {remaining}/{quota_total} requests left"
        )
        if plan == "free" and remaining <= 3:
            footer += "\n🔼 _Nak lebih? /subscribe_"

        await thinking.edit_text(reply + footer, parse_mode="Markdown")

    except Exception as e:
        err = str(e)
        if "rate_limit" in err.lower():
            await thinking.edit_text(
                "⚠️ Terlalu ramai request sekarang. Cuba lagi dalam 10 saat."
            )
        else:
            await thinking.edit_text(
                "❌ Ralat berlaku. Cuba lagi.\n\n"
                f"_Error: {err[:100]}_",
                parse_mode="Markdown"
            )


# ── /clear — reset conversation history ──────────────────

async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _clear_history(update.effective_user.id)
    await update.message.reply_text(
        "🗑️ Conversation history cleared.\n"
        "Kita start fresh! Tanya apa-apa."
    )


# ── /myplan — semak plan semasa ───────────────────────────

async def cmd_myplan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user    = await get_user(user_id)

    if not user:
        await update.message.reply_text("Sila /start dahulu.")
        return

    plan        = user["plan"]
    used        = user["usage_count"] or 0
    quota       = PLANS[plan]["quota"]
    remaining   = max(0, quota - used)
    expires     = user.get("expires_at")

    plan_emoji = {"free": "🆓", "basic": "⭐", "pro": "🔥"}.get(plan, "🆓")
    model_name = "GPT-OSS 120B" if plan == "pro" else "GPT-OSS 20B"

    expire_text = ""
    if expires:
        expire_text = f"\n📅 Aktif sehingga: {expires.strftime('%d %b %Y')}"

    keyboard = []
    if plan != "pro":
        keyboard = [[InlineKeyboardButton("🔼 Upgrade Plan", callback_data="subscribe")]]

    await update.message.reply_text(
        f"{plan_emoji} *Plan Semasa: {plan.upper()}*\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"🤖 AI Model: {model_name}\n"
        f"💬 Requests: {used}/{quota} bulan ini\n"
        f"✅ Remaining: {remaining} requests\n"
        f"{expire_text}\n\n"
        + (
            "🆓 *Free Plan Limitations:*\n"
            "• 10 requests/bulan\n"
            "• Model standard\n"
            "• Tiada invoice generator\n\n"
            "Upgrade untuk unlimited + invoice PDF! 👆"
            if plan == "free" else
            f"🎉 Kau sedang enjoy plan {plan.upper()}!"
        ),
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard) if keyboard else None
    )
