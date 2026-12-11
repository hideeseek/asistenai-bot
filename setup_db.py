"""
Jalankan sekali untuk init database tables dalam Supabase.
Usage: python setup_db.py
"""

import asyncio
import asyncpg
from config import DATABASE_URL
from database.models import CREATE_TABLES_SQL


async def main():
    print("🔄 Connecting to database...")
    conn = await asyncpg.connect(DATABASE_URL)

    print("🔄 Creating tables...")
    await conn.execute(CREATE_TABLES_SQL)

    # Verify
    tables = await conn.fetch("""
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public'
        ORDER BY tablename
    """)
    print(f"✅ Tables ready: {[t['tablename'] for t in tables]}")

    await conn.close()
    print("✅ Database setup complete!")


if __name__ == "__main__":
    asyncio.run(main())
