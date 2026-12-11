"""
Rate limiter — semak quota user sebelum proses AI request
"""

from datetime import date
from database.db import get_pool, get_user
from config import PLANS


async def check_quota(user_id: int) -> tuple[bool, str]:
    """
    Returns (can_proceed: bool, error_message: str)
    error_message kosong kalau can_proceed = True
    """
    user = await get_user(user_id)
    if not user:
        return False, "Sila /start dahulu untuk guna bot ni."

    plan  = user["plan"]
    quota = PLANS[plan]["quota"]
    used  = user["usage_count"] or 0

    # Reset kalau bulan baru (backup — scheduler dah handle ini)
    today      = date.today()
    reset_date = user["usage_reset"]
    if reset_date and reset_date.month < today.month or reset_date.year < today.year:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                UPDATE users
                SET usage_count = 0,
                    usage_reset = CURRENT_DATE
                WHERE user_id = $1
            """, user_id)
        used = 0

    if used >= quota:
        plan_emoji = {"free": "🆓", "basic": "⭐", "pro": "🔥"}.get(plan, "")
        return False, (
            f"❌ *Quota {plan_emoji} {plan.upper()} habis!*\n\n"
            f"Kau dah guna *{used}/{quota}* requests bulan ini.\n"
            f"Quota akan reset pada 1hb bulan depan.\n\n"
            + (
                "🔼 Upgrade ke *Basic* (100 req) atau *Pro* (Unlimited)\nketik /subscribe"
                if plan == "free" else
                "🔄 Renew subscription kau dengan /subscribe"
            )
        )

    return True, ""
