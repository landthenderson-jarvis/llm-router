from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
import json
import time

from services.router import select_provider
from services.llm_client import call_provider
from services.database import log_usage, validate_api_key

router = APIRouter()


class ChatRequest(BaseModel):
    model: Optional[str] = None
    messages: list
    stream: Optional[bool] = False
    temperature: Optional[float] = None
    max_tokens: Optional[int] = 4096


@router.post("/chat/completions")
async def chat_completions(
    req: ChatRequest,
    authorization: Optional[str] = Header(None)
):
    # Extract API key
    api_key = None
    if authorization and authorization.startswith("Bearer "):
        api_key = authorization[7:]
        if not await validate_api_key(api_key):
            raise HTTPException(status_code=401, detail="Invalid API key")

    # Select provider and model
    provider, model = await select_provider(
        messages=req.messages,
        preferred_model=req.model,
        api_key=api_key
    )

    kwargs = {}
    if req.temperature is not None:
        kwargs["temperature"] = req.temperature
    if req.max_tokens:
        kwargs["max_tokens"] = req.max_tokens

    if req.stream:
        return StreamingResponse(
            _stream_response(provider, model, req.messages, api_key, **kwargs),
            media_type="text/event-stream",
            headers={"X-Router-Provider": provider, "X-Router-Model": model}
        )

    # Non-streaming
    result = None
    async for chunk in call_provider(provider, model, req.messages, stream=False, **kwargs):
        result = chunk

    if not result:
        raise HTTPException(status_code=500, detail="No response from provider")

    # Log usage
    if api_key:
        await log_usage(
            api_key, provider, model,
            result["prompt_tokens"], result["completion_tokens"], result["cost"]
        )

    # Return OpenAI-compatible response
    return {
        "id": f"chatcmpl-{int(time.time())}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": result["content"]},
            "finish_reason": "stop"
        }],
        "usage": {
            "prompt_tokens": result["prompt_tokens"],
            "completion_tokens": result["completion_tokens"],
            "total_tokens": result["prompt_tokens"] + result["completion_tokens"]
        },
        "x_router": {
            "provider": provider,
            "cost_usd": round(result["cost"], 6)
        }
    }


async def _stream_response(provider, model, messages, api_key, **kwargs):
    prompt_tokens = completion_tokens = 0
    cost = 0.0

    async for chunk in call_provider(provider, model, messages, stream=True, **kwargs):
        if isinstance(chunk, str):
            yield f"data: {chunk}\n\n"
            # Try to extract token usage from final chunk
            try:
                data = json.loads(chunk)
                usage = data.get("usage", {})
                if usage:
                    from services.pricing import calculate_cost
                    prompt_tokens = usage.get("prompt_tokens", 0)
                    completion_tokens = usage.get("completion_tokens", 0)
                    cost = calculate_cost(model, prompt_tokens, completion_tokens)
            except Exception:
                pass

    yield "data: [DONE]\n\n"

    if api_key and (prompt_tokens or completion_tokens):
        await log_usage(api_key, provider, model,
                        prompt_tokens, completion_tokens, cost)
