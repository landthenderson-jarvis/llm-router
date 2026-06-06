# Cost per 1K tokens (input, output) in USD
MODEL_COSTS = {
    # Anthropic
    "claude-opus-4-5":          (0.015,  0.075),
    "claude-sonnet-4-5":        (0.003,  0.015),
    "claude-haiku-4-5":         (0.00025, 0.00125),
    # Google Gemini
    "gemini-2.0-flash":         (0.00010, 0.00040),
    "gemini-1.5-pro":           (0.00125, 0.00500),
    "gemini-1.5-flash":         (0.000075, 0.00030),
    # Perplexity
    "llama-3.1-sonar-small-128k-online": (0.0002, 0.0002),
    "llama-3.1-sonar-large-128k-online": (0.001,  0.001),
    "llama-3.1-sonar-huge-128k-online":  (0.005,  0.005),
    # Ollama (local - free)
    "ollama":                   (0.0, 0.0),
}

# Default cost if model not found
DEFAULT_COST = (0.001, 0.002)


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    key = model.lower()
    # Match by prefix for ollama models
    if any(key.startswith(p) for p in ["llama", "mistral", "gemma", "phi", "qwen", "deepseek"]):
        input_cost, output_cost = 0.0, 0.0
    else:
        input_cost, output_cost = MODEL_COSTS.get(key, DEFAULT_COST)

    return (prompt_tokens / 1000 * input_cost) + (completion_tokens / 1000 * output_cost)


def get_model_pricing() -> dict:
    return {model: {"input_per_1k": v[0], "output_per_1k": v[1]}
            for model, v in MODEL_COSTS.items()}
