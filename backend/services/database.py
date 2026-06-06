import aiosqlite
import os
from datetime import date

DB_PATH = os.getenv("DB_PATH", "/data/router.db")

async def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                daily_budget REAL DEFAULT 1.0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                active INTEGER DEFAULT 1
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS usage_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                api_key TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                prompt_tokens INTEGER DEFAULT 0,
                completion_tokens INTEGER DEFAULT 0,
                cost REAL DEFAULT 0.0,
                date TEXT NOT NULL,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS provider_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider TEXT UNIQUE NOT NULL,
                api_key TEXT,
                base_url TEXT,
                enabled INTEGER DEFAULT 1,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS routing_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                condition_type TEXT NOT NULL,
                condition_value TEXT NOT NULL,
                target_provider TEXT NOT NULL,
                priority INTEGER DEFAULT 0,
                active INTEGER DEFAULT 1
            )
        """)
        # Insert default admin key if none exist
        await db.execute("""
            INSERT OR IGNORE INTO api_keys (key, name, daily_budget)
            VALUES ('sk-router-admin-key', 'Admin', 999.0)
        """)
        # Insert default provider configs
        defaults = [
            ("ollama", "", "http://ollama:11434/v1", 1),
            ("anthropic", "", "https://api.anthropic.com", 1),
            ("perplexity", "", "https://api.perplexity.ai", 1),
            ("gemini", "", "https://generativelanguage.googleapis.com/v1beta/openai", 1),
        ]
        for provider, key, url, enabled in defaults:
            await db.execute("""
                INSERT OR IGNORE INTO provider_keys (provider, api_key, base_url, enabled)
                VALUES (?, ?, ?, ?)
            """, (provider, key, url, enabled))
        await db.commit()


async def get_daily_spend(api_key: str) -> float:
    async with aiosqlite.connect(DB_PATH) as db:
        today = str(date.today())
        row = await db.execute_fetchone(
            "SELECT COALESCE(SUM(cost), 0) FROM usage_log WHERE api_key=? AND date=?",
            (api_key, today)
        )
        return row[0] if row else 0.0


async def get_daily_budget(api_key: str) -> float:
    async with aiosqlite.connect(DB_PATH) as db:
        row = await db.execute_fetchone(
            "SELECT daily_budget FROM api_keys WHERE key=?", (api_key,)
        )
        return row[0] if row else 0.0


async def log_usage(api_key: str, provider: str, model: str,
                    prompt_tokens: int, completion_tokens: int, cost: float):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO usage_log (api_key, provider, model, prompt_tokens, completion_tokens, cost, date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (api_key, provider, model, prompt_tokens, completion_tokens, cost, str(date.today())))
        await db.commit()


async def get_provider_config(provider: str) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        row = await db.execute_fetchone(
            "SELECT api_key, base_url, enabled FROM provider_keys WHERE provider=?",
            (provider,)
        )
        if row:
            return {"api_key": row[0], "base_url": row[1], "enabled": bool(row[2])}
        return {}


async def get_all_providers() -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM provider_keys") as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def update_provider_config(provider: str, api_key: str, base_url: str, enabled: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE provider_keys SET api_key=?, base_url=?, enabled=?, updated_at=CURRENT_TIMESTAMP
            WHERE provider=?
        """, (api_key, base_url, int(enabled), provider))
        await db.commit()


async def get_usage_stats(api_key: str = None, days: int = 7) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if api_key:
            async with db.execute("""
                SELECT date, provider, model,
                       SUM(prompt_tokens) as prompt_tokens,
                       SUM(completion_tokens) as completion_tokens,
                       SUM(cost) as cost,
                       COUNT(*) as requests
                FROM usage_log
                WHERE api_key=? AND date >= date('now', ?)
                GROUP BY date, provider, model
                ORDER BY date DESC
            """, (api_key, f'-{days} days')) as cursor:
                rows = await cursor.fetchall()
        else:
            async with db.execute("""
                SELECT date, provider, model,
                       SUM(prompt_tokens) as prompt_tokens,
                       SUM(completion_tokens) as completion_tokens,
                       SUM(cost) as cost,
                       COUNT(*) as requests
                FROM usage_log
                WHERE date >= date('now', ?)
                GROUP BY date, provider, model
                ORDER BY date DESC
            """, (f'-{days} days',)) as cursor:
                rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def validate_api_key(key: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        row = await db.execute_fetchone(
            "SELECT id FROM api_keys WHERE key=? AND active=1", (key,)
        )
        return row is not None
