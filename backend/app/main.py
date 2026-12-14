import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import weakref

from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import _IS_SQLITE, engine
from app.routers import auth, emprestimos, financeiro, usuarios

VERSAO_ALEMBIC_ESPERADA = "0004"
ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"
_MIGRACOES_OK = False
_MIGRATE_LOCKS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
    weakref.WeakKeyDictionary()
)


def _obter_migrate_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _MIGRATE_LOCKS.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _MIGRATE_LOCKS[loop] = lock
    return lock


def _executar_alembic_upgrade_sincrono() -> None:
    cfg = AlembicConfig(str(ALEMBIC_INI_PATH))
    alembic_command.upgrade(cfg, "head")


async def _obter_versao_alembic(conn) -> str | None:
    reg = (await conn.execute(text("SELECT to_regclass('public.alembic_version')"))).scalar()
    if not reg:
        return None
    return (await conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))).scalar()


async def garantir_banco_migrado() -> None:
    global _MIGRACOES_OK
    if _MIGRACOES_OK or not settings.auto_migrate or _IS_SQLITE:
        return

    async with _obter_migrate_lock():
        if _MIGRACOES_OK:
            return
        async with engine.connect() as conn:
            versao = await _obter_versao_alembic(conn)
            if versao == VERSAO_ALEMBIC_ESPERADA:
                _MIGRACOES_OK = True
                return

        # Garante exclusividade entre cold-starts simultâneos em ambiente serverless
        async with engine.begin() as lock_conn:
            await lock_conn.execute(text("SELECT pg_advisory_xact_lock(948271)"))
            versao_atual = await _obter_versao_alembic(lock_conn)
            if versao_atual != VERSAO_ALEMBIC_ESPERADA:
                await asyncio.to_thread(_executar_alembic_upgrade_sincrono)

        _MIGRACOES_OK = True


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
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)


@app.middleware("http")
async def middleware_migracoes(request: Request, call_next):
    await garantir_banco_migrado()
    return await call_next(request)


origens_set = {
    settings.frontend_url_efetiva,
    "http://localhost:4200",
    "http://127.0.0.1:4200",
}
if settings.vercel_url:
    origens_set.add(f"https://{settings.vercel_url.strip()}".rstrip("/"))
if settings.vercel_project_production_url:
    origens_set.add(f"https://{settings.vercel_project_production_url.strip()}".rstrip("/"))
origens_permitidas = [o for o in origens_set if o]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origens_permitidas,
    allow_origin_regex=r"^https://.*\.vercel\.app$",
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
