from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from routers import chat, budget, models, admin
from services.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield

app = FastAPI(
    title="LLM Router API",
    description="Cost-aware multi-LLM routing middleware",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/v1", tags=["Chat"])
app.include_router(budget.router, prefix="/api/budget", tags=["Budget"])
app.include_router(models.router, prefix="/api/models", tags=["Models"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin"])

@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}
