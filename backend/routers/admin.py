from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from services.database import (
    get_all_providers, update_provider_config,
    get_usage_stats
)
import aiosqlite
import os
import secrets

DB_PATH = os.getenv("DB_PATH", "/data/router.db")
router = APIRouter()


class ProviderUpdate(BaseModel):
    api_key: Optional[str] = ""
    base_url: Optional[str] = ""
    enabled: Optional[bool] = True


class ApiKeyCreate(BaseModel):
    name: str
    daily_budget: float = 1.0


@router.get("/providers")
async def list_providers():
    providers = await get_all_providers()
    # Mask API keys
    for p in providers:
        key = p.get("api_key") or ""
        p["api_key_set"] = bool(key)
        p["api_key"] = f"...{key[-4:]}" if len(key) > 4 else ("set" if key else "")
    return {"providers": providers}


@router.put("/providers/{provider}")
async def update_provider(provider: str, body: ProviderUpdate):
    await update_provider_config(
        provider,
        body.api_key or "",
        body.base_url or "",
        body.enabled if body.enabled is not None else True
    )
    return {"status": "updated", "provider": provider}


@router.get("/keys")
async def list_api_keys():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT id, name, daily_budget, created_at, active FROM api_keys") as cur:
            rows = await cur.fetchall()
    return {"keys": [dict(r) for r in rows]}


@router.post("/keys")
async def create_api_key(body: ApiKeyCreate):
    key = f"sk-router-{secrets.token_urlsafe(24)}"
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO api_keys (key, name, daily_budget) VALUES (?, ?, ?)",
            (key, body.name, body.daily_budget)
        )
        await db.commit()
    return {"key": key, "name": body.name, "daily_budget": body.daily_budget}


@router.delete("/keys/{key_id}")
async def delete_api_key(key_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE api_keys SET active=0 WHERE id=?", (key_id,))
        await db.commit()
    return {"status": "deactivated", "id": key_id}


@router.get("/stats")
async def global_stats():
    stats = await get_usage_stats(api_key=None, days=30)
    return {"stats": stats}
