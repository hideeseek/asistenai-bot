"""
Database layer — asyncpg connection pool
Semua query bot pergi melalui sini
"""

import asyncpg
import logging
from datetime import date, datetime
from config import DATABASE_URL

log = logging.getLogger("asistenai.db")

_pool: asyncpg.Pool | None = None


# ── Pool management ───────────────────────────────────────

async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            DATABASE_URL,
            min_size=2,
            max_size=10,
            command_timeout=30,
            statement_cache_size=0,   # required for Supabase PgBouncer
        )
        log.info("✅ DB pool created.")
    return _pool


async def close_pool():
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


# ── Users ─────────────────────────────────────────────────

async def get_user(user_id: int) -> asyncpg.Record | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT * FROM users WHERE user_id = $1", user_id
        )


async def create_user(user_id: int, username: str | None, full_name: str | None):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO users (user_id, username, full_name)
            VALUES ($1, $2, $3)
            ON CONFLICT (user_id) DO UPDATE
                SET username  = EXCLUDED.username,
                    full_name = EXCLUDED.full_name
        """, user_id, username, full_name)


async def increment_usage(user_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            UPDATE users
            SET usage_count = usage_count + 1
            WHERE user_id = $1
        """, user_id)


async def reset_monthly_usage():
    """Dipanggil scheduler setiap 1hb — zero semua usage count."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute("""
            UPDATE users
            SET usage_count = 0,
                usage_reset = CURRENT_DATE
            WHERE usage_reset < DATE_TRUNC('month', CURRENT_DATE)
        """)
    log.info(f"Usage reset: {result}")


async def upgrade_user(user_id: int, plan: str, expires_at: datetime):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            UPDATE users
            SET plan          = $2,
                subscribed_at = NOW(),
                expires_at    = $3,
                usage_count   = 0
            WHERE user_id = $1
        """, user_id, plan, expires_at)


async def downgrade_expired_users() -> list[int]:
    """Downgrade users yang subscription dah expire. Return list user_id."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            UPDATE users
            SET plan = 'free'
            WHERE plan != 'free'
              AND expires_at IS NOT NULL
              AND expires_at < NOW()
            RETURNING user_id
        """)
    return [r["user_id"] for r in rows]


async def get_seller_profile(user_id: int) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT seller_profile FROM users WHERE user_id = $1", user_id
        )
    if row and row["seller_profile"]:
        import json
        return json.loads(row["seller_profile"]) if isinstance(row["seller_profile"], str) else dict(row["seller_profile"])
    return None


async def save_seller_profile(user_id: int, profile: dict):
    import json
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET seller_profile = $1 WHERE user_id = $2",
            json.dumps(profile), user_id
        )


# ── Payments ──────────────────────────────────────────────

async def create_payment(user_id: int, bill_code: str, plan: str, amount: float):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO payments (user_id, bill_code, plan, amount)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (bill_code) DO NOTHING
        """, user_id, bill_code, plan, amount)


async def mark_payment_paid(bill_code: str) -> asyncpg.Record | None:
    """
    Mark payment as paid dan return payment record.
    Return None kalau dah paid sebelum ni (idempotent).
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("""
            UPDATE payments
            SET status  = 'paid',
                paid_at = NOW()
            WHERE bill_code = $1
              AND status    = 'pending'
            RETURNING *
        """, bill_code)
    return row


# ── Invoices ──────────────────────────────────────────────

async def save_invoice(
    user_id: int,
    invoice_no: str,
    client_name: str,
    client_email: str,
    items: list[dict],
    subtotal: float,
    total: float,
    notes: str = "",
):
    import json
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO invoices
                (user_id, invoice_no, client_name, client_email,
                 items, subtotal, total, notes)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
        """, user_id, invoice_no, client_name, client_email,
             json.dumps(items), subtotal, total, notes)


async def get_user_invoices(user_id: int, limit: int = 10) -> list[asyncpg.Record]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch("""
            SELECT invoice_no, client_name, total, status, created_at
            FROM invoices
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT $2
        """, user_id, limit)


# ── Stats (untuk /status admin command) ───────────────────

async def get_stats() -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        total_users = await conn.fetchval("SELECT COUNT(*) FROM users")
        paid_users  = await conn.fetchval(
            "SELECT COUNT(*) FROM users WHERE plan != 'free'"
        )
        revenue_month = await conn.fetchval("""
            SELECT COALESCE(SUM(amount), 0)
            FROM payments
            WHERE status = 'paid'
              AND created_at >= DATE_TRUNC('month', NOW())
        """)
        revenue_total = await conn.fetchval("""
            SELECT COALESCE(SUM(amount), 0)
            FROM payments WHERE status = 'paid'
        """)
        invoices_today = await conn.fetchval("""
            SELECT COUNT(*) FROM invoices
            WHERE created_at >= CURRENT_DATE
        """)
    return {
        "total_users":    total_users,
        "paid_users":     paid_users,
        "revenue_month":  float(revenue_month),
        "revenue_total":  float(revenue_total),
        "invoices_today": invoices_today,
    }
