import httpx
import json
from services.database import get_provider_config
from services.pricing import calculate_cost

TIMEOUT = 120.0


async def call_provider(provider: str, model: str, messages: list,
                        stream: bool = False, **kwargs):
    cfg = await get_provider_config(provider)
    if not cfg:
        raise ValueError(f"Provider '{provider}' not configured")

    if provider == "anthropic":
        return await _call_anthropic(cfg, model, messages, stream, **kwargs)
    else:
        return await _call_openai_compat(cfg, provider, model, messages, stream, **kwargs)


async def _call_anthropic(cfg: dict, model: str, messages: list,
                           stream: bool, **kwargs):
    api_key = cfg["api_key"]
    if not api_key:
        raise ValueError("Anthropic API key not configured")

    # Separate system message
    system = None
    filtered = []
    for m in messages:
        if m["role"] == "system":
            system = m["content"]
        else:
            filtered.append(m)

    payload = {
        "model": model,
        "max_tokens": kwargs.get("max_tokens", 4096),
        "messages": filtered,
    }
    if system:
        payload["system"] = system
    if kwargs.get("temperature") is not None:
        payload["temperature"] = kwargs["temperature"]

    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    if stream:
        payload["stream"] = True
        headers["accept"] = "text/event-stream"

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        if stream:
            async with client.stream("POST",
                                     f"{cfg['base_url']}/v1/messages",
                                     json=payload, headers=headers) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("data: "):
                        yield line[6:]
        else:
            resp = await client.post(
                f"{cfg['base_url']}/v1/messages",
                json=payload, headers=headers
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["content"][0]["text"]
            usage = data.get("usage", {})
            prompt_tokens = usage.get("input_tokens", 0)
            completion_tokens = usage.get("output_tokens", 0)
            cost = calculate_cost(model, prompt_tokens, completion_tokens)
            yield {
                "content": content,
                "model": model,
                "provider": "anthropic",
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cost": cost,
            }


async def _call_openai_compat(cfg: dict, provider: str, model: str,
                               messages: list, stream: bool, **kwargs):
    api_key = cfg.get("api_key") or "ollama"
    base_url = cfg["base_url"].rstrip("/")

    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": kwargs.get("max_tokens", 4096),
        "stream": stream,
    }
    if kwargs.get("temperature") is not None:
        payload["temperature"] = kwargs["temperature"]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        if stream:
            async with client.stream("POST",
                                     f"{base_url}/chat/completions",
                                     json=payload, headers=headers) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("data: "):
                        yield line[6:]
        else:
            resp = await client.post(
                f"{base_url}/chat/completions",
                json=payload, headers=headers
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            prompt_tokens = usage.get("prompt_tokens", 0)
            completion_tokens = usage.get("completion_tokens", 0)
            cost = calculate_cost(model, prompt_tokens, completion_tokens)
            yield {
                "content": content,
                "model": model,
                "provider": provider,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cost": cost,
            }
