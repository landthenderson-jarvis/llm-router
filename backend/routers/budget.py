from fastapi import APIRouter, Header, HTTPException
from typing import Optional
from services.database import get_daily_spend, get_daily_budget, get_usage_stats

router = APIRouter()


@router.get("/status")
async def budget_status(authorization: Optional[str] = Header(None)):
    api_key = _extract_key(authorization)
    spend = await get_daily_spend(api_key)
    budget = await get_daily_budget(api_key)
    return {
        "daily_spend_usd": round(spend, 6),
        "daily_budget_usd": budget,
        "remaining_usd": round(max(0.0, budget - spend), 6),
        "percent_used": round((spend / budget * 100) if budget else 0, 1)
    }


@router.get("/history")
async def budget_history(
    days: int = 7,
    authorization: Optional[str] = Header(None)
):
    api_key = _extract_key(authorization)
    stats = await get_usage_stats(api_key, days)
    return {"days": days, "usage": stats}


@router.get("/summary")
async def budget_summary(authorization: Optional[str] = Header(None)):
    api_key = _extract_key(authorization)
    stats = await get_usage_stats(api_key, 30)

    by_provider = {}
    total_cost = 0.0
    total_requests = 0

    for row in stats:
        p = row["provider"]
        if p not in by_provider:
            by_provider[p] = {"cost": 0.0, "requests": 0, "tokens": 0}
        by_provider[p]["cost"] += row["cost"]
        by_provider[p]["requests"] += row["requests"]
        by_provider[p]["tokens"] += row["prompt_tokens"] + row["completion_tokens"]
        total_cost += row["cost"]
        total_requests += row["requests"]

    return {
        "period_days": 30,
        "total_cost_usd": round(total_cost, 4),
        "total_requests": total_requests,
        "by_provider": {k: {**v, "cost": round(v["cost"], 4)}
                        for k, v in by_provider.items()},
        "savings_vs_gpt4": round(max(0, total_requests * 0.03 - total_cost), 4)
    }


def _extract_key(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.startswith("Bearer "):
        return authorization[7:]
    return None
