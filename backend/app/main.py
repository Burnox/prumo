from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import engine
from app.routers import auth, emprestimos, financeiro, usuarios


@asynccontextmanager
async def lifespan(app: FastAPI):
    # O schema, categorias do sistema, planos (FREE/PRO) e dados iniciais
    # são gerenciados pelas migrações do Alembic (`alembic upgrade head`).
    yield
    await engine.dispose()


app = FastAPI(
    title="Prumo — Gestão Financeira Multi-usuário API",
    version="3.0.0",
    lifespan=lifespan,
)

origens_permitidas = list(
    {
        settings.frontend_url,
        "http://localhost:4200",
        "http://127.0.0.1:4200",
    }
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origens_permitidas,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(usuarios.router, prefix="/api/v1")
app.include_router(financeiro.router, prefix="/api/v1")
app.include_router(emprestimos.router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["Health"])
async def healthcheck() -> dict[str, str]:
    return {"status": "ok", "version": "3.0.0"}
