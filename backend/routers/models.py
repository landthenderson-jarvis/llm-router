from fastapi import APIRouter
from services.database import get_all_providers
from services.pricing import get_model_pricing

router = APIRouter()


@router.get("/list")
async def list_models():
    providers = await get_all_providers()
    pricing = get_model_pricing()

    models = []
    for p in providers:
        if not p["enabled"]:
            continue
        provider = p["provider"]
        for model, costs in pricing.items():
            if _model_belongs_to(model, provider):
                models.append({
                    "id": model,
                    "provider": provider,
                    "input_cost_per_1k": costs["input_per_1k"],
                    "output_cost_per_1k": costs["output_per_1k"],
                    "available": bool(p.get("api_key") or provider == "ollama")
                })

    # Always add local Ollama models
    if any(p["provider"] == "ollama" and p["enabled"] for p in providers):
        models.append({
            "id": "llama3.2:3b",
            "provider": "ollama",
            "input_cost_per_1k": 0.0,
            "output_cost_per_1k": 0.0,
            "available": True
        })

    return {"models": models}


def _model_belongs_to(model: str, provider: str) -> bool:
    mapping = {
        "anthropic": ["claude"],
        "gemini": ["gemini"],
        "perplexity": ["sonar"],
        "ollama": ["llama", "mistral", "gemma", "phi", "qwen"],
    }
    prefixes = mapping.get(provider, [])
    return any(model.startswith(p) for p in prefixes)
