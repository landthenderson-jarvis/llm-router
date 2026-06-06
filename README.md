# LLM Router

> Cost-aware multi-LLM routing middleware. One API endpoint, multiple AI backends, automatic budget management.

![Dashboard](https://img.shields.io/badge/Dashboard-Port%203000-00d4ff?style=flat-square)
![API](https://img.shields.io/badge/API-Port%208000-00ff9d?style=flat-square)
![License](https://img.shields.io/badge/License-Commercial-ff6b35?style=flat-square)

## What It Does

LLM Router sits between your apps and multiple AI providers. It:
- **Routes queries** to the cheapest capable model automatically
- **Tracks spend** per API key with hard daily budget caps
- **Falls back** to free local Ollama when budgets are hit
- **Keeps sensitive data local** — detected keywords never leave your machine
- **OpenAI-compatible** — drop it into any app that uses the OpenAI SDK

```
Your App → LLM Router → Ollama (free, local)
                      → Gemini Flash (cheap)
                      → Perplexity (web search)
                      → Claude (complex reasoning)
```

## Quick Start

### Prerequisites
- Docker + Docker Compose
- Ollama running on host (optional but recommended)

### 1. Clone and start

```bash
git clone https://github.com/YOUR_USERNAME/llm-router.git
cd llm-router
docker compose up -d
```

### 2. Open the dashboard

```
http://localhost:3000
```

Default admin API key: `sk-router-admin-key`

### 3. Configure providers

Go to **Providers** tab and add your API keys:

| Provider | Get Key |
|---|---|
| Anthropic (Claude) | https://console.anthropic.com |
| Google (Gemini) | https://aistudio.google.com |
| Perplexity | https://www.perplexity.ai/settings/api |
| Ollama | Local — no key needed |

### 4. Connect your app

The router is OpenAI-compatible. Just change the base URL:

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="sk-router-admin-key"   # your router key
)

response = client.chat.completions.create(
    model="auto",   # let the router decide, or specify a model
    messages=[{"role": "user", "content": "Hello!"}]
)
print(response.choices[0].message.content)
# Response includes x_router field showing which provider was used
```

## Routing Logic

The router classifies each query and picks a provider:

| Signal | Provider Selected |
|---|---|
| Sensitive keywords (password, SCADA, confidential) | Ollama (local only) |
| Web search needed (latest, current, today) | Perplexity |
| Long context (>50K tokens) | Gemini 1.5 Pro |
| Complex reasoning (analyze, debug, code) | Claude Haiku |
| Budget exhausted for paid providers | Ollama fallback |
| Default | Gemini Flash (cheapest paid) |

## API Reference

All endpoints require `Authorization: Bearer <your-key>` header.

### Chat (OpenAI-compatible)
```
POST /v1/chat/completions
```

### Budget
```
GET  /api/budget/status       — today's spend vs budget
GET  /api/budget/history      — daily breakdown (pass ?days=7)
GET  /api/budget/summary      — 30-day totals by provider
```

### Admin
```
GET  /api/admin/providers         — list provider configs
PUT  /api/admin/providers/{name}  — update provider key/url
GET  /api/admin/keys              — list API keys
POST /api/admin/keys              — create new key with budget
DELETE /api/admin/keys/{id}       — deactivate key
```

## Ollama on Host Machine

If Ollama runs on your host (not in Docker), update the Ollama base URL in the Providers tab to:

```
http://host.docker.internal:11434/v1   # Windows/Mac
http://172.17.0.1:11434/v1             # Linux
```

## Jetson / ARM Deployment

Works on Jetson Orin with minor changes:

```bash
# Build for ARM64
docker compose build --platform linux/arm64
docker compose up -d
```

Point the Ollama URL at `http://localhost:11434/v1` since Ollama runs natively on the Jetson.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DB_PATH` | `/data/router.db` | SQLite database location |

## Project Structure

```
llm-router/
├── backend/
│   ├── main.py              # FastAPI app
│   ├── routers/
│   │   ├── chat.py          # /v1/chat/completions
│   │   ├── budget.py        # budget tracking API
│   │   ├── models.py        # model listing
│   │   └── admin.py         # provider + key management
│   ├── services/
│   │   ├── database.py      # SQLite async operations
│   │   ├── router.py        # routing decision engine
│   │   ├── llm_client.py    # provider HTTP clients
│   │   └── pricing.py       # cost calculation
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   └── index.html           # single-file React dashboard
├── docker/
│   └── nginx.conf
├── docker-compose.yml
└── README.md
```

## Roadmap

- [ ] Streaming response support
- [ ] Per-user usage dashboards
- [ ] Slack/email alerts on budget threshold
- [ ] Custom routing rules UI
- [ ] Multi-tenant SaaS mode
- [ ] Model benchmarking / quality scoring

## License

Commercial use requires a license. Contact [your contact] for pricing.
Personal/evaluation use is free.
