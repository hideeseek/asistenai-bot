"""
SQL schema — jalankan sekali masa setup Supabase
Copy paste ke Supabase SQL Editor → Run
"""

CREATE_TABLES_SQL = """

-- ── Users ──────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    user_id         BIGINT PRIMARY KEY,
    username        TEXT,
    full_name       TEXT,
    plan            TEXT DEFAULT 'free'
                    CHECK (plan IN ('free','basic','pro')),
    usage_count     INTEGER DEFAULT 0,
    usage_reset     DATE DEFAULT CURRENT_DATE,
    subscribed_at   TIMESTAMP,
    expires_at      TIMESTAMP,
    seller_profile  JSONB,          -- simpan info syarikat untuk invoice
    created_at      TIMESTAMP DEFAULT NOW(),
    updated_at      TIMESTAMP DEFAULT NOW()
);

-- ── Invoices ───────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS invoices (
    id              SERIAL PRIMARY KEY,
    user_id         BIGINT REFERENCES users(user_id) ON DELETE CASCADE,
    invoice_no      TEXT UNIQUE NOT NULL,
    client_name     TEXT NOT NULL,
    client_email    TEXT,
    items           JSONB NOT NULL,     -- [{desc, qty, unit_price}]
    subtotal        NUMERIC(12,2),
    tax_amount      NUMERIC(12,2) DEFAULT 0,
    total           NUMERIC(12,2) NOT NULL,
    notes           TEXT,
    status          TEXT DEFAULT 'unpaid'
                    CHECK (status IN ('unpaid','paid','cancelled')),
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ── Payments ───────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS payments (
    id              SERIAL PRIMARY KEY,
    user_id         BIGINT REFERENCES users(user_id) ON DELETE CASCADE,
    bill_code       TEXT UNIQUE NOT NULL,
    plan            TEXT NOT NULL,
    amount          NUMERIC(10,2) NOT NULL,
    status          TEXT DEFAULT 'pending'
                    CHECK (status IN ('pending','paid','failed')),
    paid_at         TIMESTAMP,
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ── Indexes ────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_users_plan ON users(plan);
CREATE INDEX IF NOT EXISTS idx_users_expires ON users(expires_at);
CREATE INDEX IF NOT EXISTS idx_invoices_user ON invoices(user_id);
CREATE INDEX IF NOT EXISTS idx_payments_user ON payments(user_id);
CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(status);

-- ── Auto-update updated_at ─────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_users_updated ON users;
CREATE TRIGGER trg_users_updated
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

"""

# Jalankan dalam Python bila nak init DB:
# import asyncpg, asyncio
# async def init():
#     conn = await asyncpg.connect(DATABASE_URL)
#     await conn.execute(CREATE_TABLES_SQL)
#     await conn.close()
# asyncio.run(init())
