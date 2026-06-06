import re
from services.database import get_daily_spend, get_daily_budget, get_provider_config

# Provider routing tiers (cheapest first)
ROUTING_TIERS = [
    "ollama",       # Free - always try first
    "gemini",       # Cheapest paid
    "perplexity",   # Mid - web search
    "anthropic",    # Premium - complex reasoning
]

# Keywords that suggest web search is needed
WEB_SEARCH_KEYWORDS = [
    "latest", "current", "today", "recent", "news", "now",
    "price", "stock", "weather", "who won", "what happened",
    "2024", "2025", "2026"
]

# Keywords that suggest complex reasoning
REASONING_KEYWORDS = [
    "analyze", "explain", "compare", "design", "architect",
    "debug", "code", "write", "plan", "strategy", "review"
]

# Data that should stay local
SENSITIVE_KEYWORDS = [
    "password", "secret", "private", "internal", "confidential",
    "ssn", "credit card", "scada", "plc", "ot network", "ics"
]


def classify_query(messages: list) -> dict:
    """Analyze messages to determine routing hints."""
    text = " ".join(
        m.get("content", "") if isinstance(m.get("content"), str)
        else " ".join(c.get("text", "") for c in m.get("content", []) if isinstance(c, dict))
        for m in messages
    ).lower()

    needs_web = any(kw in text for kw in WEB_SEARCH_KEYWORDS)
    needs_reasoning = any(kw in text for kw in REASONING_KEYWORDS)
    is_sensitive = any(kw in text for kw in SENSITIVE_KEYWORDS)
    token_estimate = len(text.split()) * 1.3

    return {
        "needs_web_search": needs_web,
        "needs_reasoning": needs_reasoning,
        "is_sensitive": is_sensitive,
        "estimated_tokens": int(token_estimate),
        "is_long_context": token_estimate > 50000,
    }


async def select_provider(messages: list, preferred_model: str = None,
                           api_key: str = None) -> tuple[str, str]:
    """
    Returns (provider, model) based on query classification and budget.
    Falls back through tiers when budget is exhausted.
    """
    classification = classify_query(messages)

    # Hard rule: sensitive data stays local
    if classification["is_sensitive"]:
        cfg = await get_provider_config("ollama")
        if cfg.get("enabled"):
            return "ollama", preferred_model or "llama3.2:3b"

    # If a specific model was requested, honor it if provider has budget
    if preferred_model:
        provider = infer_provider(preferred_model)
        if provider and await has_budget(api_key, provider):
            cfg = await get_provider_config(provider)
            if cfg.get("enabled"):
                return provider, preferred_model

    # Web search queries → Perplexity if budget allows
    if classification["needs_web_search"]:
        if await has_budget(api_key, "perplexity"):
            cfg = await get_provider_config("perplexity")
            if cfg.get("enabled") and cfg.get("api_key"):
                return "perplexity", "llama-3.1-sonar-large-128k-online"

    # Long context → Gemini
    if classification["is_long_context"]:
        if await has_budget(api_key, "gemini"):
            cfg = await get_provider_config("gemini")
            if cfg.get("enabled") and cfg.get("api_key"):
                return "gemini", "gemini-1.5-pro"

    # Complex reasoning → Claude
    if classification["needs_reasoning"]:
        if await has_budget(api_key, "anthropic"):
            cfg = await get_provider_config("anthropic")
            if cfg.get("enabled") and cfg.get("api_key"):
                return "anthropic", "claude-haiku-4-5"

    # Default: walk tiers cheapest first
    for provider in ROUTING_TIERS:
        if not await has_budget(api_key, provider):
            continue
        cfg = await get_provider_config(provider)
        if not cfg.get("enabled"):
            continue
        if provider != "ollama" and not cfg.get("api_key"):
            continue
        model = get_default_model(provider)
        return provider, model

    # Final fallback - always available
    return "ollama", "llama3.2:3b"


async def has_budget(api_key: str, provider: str) -> bool:
    """Check if the api_key still has daily budget remaining."""
    if not api_key:
        return True
    if provider == "ollama":
        return True  # Always free
    spend = await get_daily_spend(api_key)
    budget = await get_daily_budget(api_key)
    return spend < budget


def infer_provider(model: str) -> str | None:
    model = model.lower()
    if "claude" in model:
        return "anthropic"
    if "gemini" in model:
        return "gemini"
    if "sonar" in model or "perplexity" in model:
        return "perplexity"
    if any(x in model for x in ["llama", "mistral", "gemma", "phi", "qwen"]):
        return "ollama"
    return None


def get_default_model(provider: str) -> str:
    defaults = {
        "ollama":     "llama3.2:3b",
        "gemini":     "gemini-2.0-flash",
        "perplexity": "llama-3.1-sonar-small-128k-online",
        "anthropic":  "claude-haiku-4-5",
    }
    return defaults.get(provider, "llama3.2:3b")
