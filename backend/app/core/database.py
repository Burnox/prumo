from collections.abc import AsyncGenerator
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.pool import NullPool


def normalizar_database_url(raw_url: str) -> tuple[str, dict]:
    """
    Normaliza URLs PostgreSQL (incluindo Neon / Vercel Marketplace) para uso com `asyncpg`:
    - Converte `postgres://` e `postgresql://` para `postgresql+asyncpg://`.
    - Remove parâmetros de query incompatíveis com `asyncpg` (`sslmode`, `channel_binding`, `pgbouncer`).
    - Ativa `ssl="require"` e `statement_cache_size=0` quando em Neon/pooler/Vercel serverless.
    """
    if not raw_url or raw_url.startswith("sqlite"):
        return raw_url, {}

    url_norm = raw_url.strip()
    if url_norm.startswith("postgres://"):
        url_norm = "postgresql+asyncpg://" + url_norm[len("postgres://") :]
    elif url_norm.startswith("postgresql://"):
        url_norm = "postgresql+asyncpg://" + url_norm[len("postgresql://") :]

    parsed = urlsplit(url_norm)
    query_items = parse_qsl(parsed.query, keep_blank_values=True)

    sslmode_val: str | None = None
    filtered_items: list[tuple[str, str]] = []
    for k, v in query_items:
        k_lower = k.lower()
        if k_lower == "sslmode":
            sslmode_val = v.lower()
        elif k_lower in {"channel_binding", "pgbouncer"}:
            continue
        else:
            filtered_items.append((k, v))

    clean_query = urlencode(filtered_items)
    clean_url = urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, clean_query, parsed.fragment)
    )

    connect_args: dict = {}
    hostname = (parsed.hostname or "").lower()
    usa_ssl = (sslmode_val or "") in {
        "require",
        "verify-ca",
        "verify-full",
    } or hostname.endswith((".neon.tech", ".supabase.co", ".vercel-storage.com"))

    if usa_ssl:
        connect_args["ssl"] = "require"

    eh_serverless = bool(os.getenv("VERCEL")) or "-pooler" in hostname or usa_ssl
    if eh_serverless:
        connect_args["statement_cache_size"] = 0

    return clean_url, connect_args


RAW_DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or os.getenv("POSTGRES_URL")
    or "postgresql+asyncpg://prumo:prumo@localhost:5432/prumo"
)
DATABASE_URL, CONNECT_ARGS = normalizar_database_url(RAW_DATABASE_URL)

_IS_SQLITE = DATABASE_URL.startswith("sqlite")
_USAR_NULL_POOL = bool(os.getenv("VERCEL")) or bool(CONNECT_ARGS.get("ssl"))

if _IS_SQLITE:
    # Mantido apenas para uso eventual de scripts legados
    engine = create_async_engine(
        DATABASE_URL,
        echo=False,
        future=True,
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    @event.listens_for(Engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.close()

elif _USAR_NULL_POOL:
    # Serverless / Neon / PgBouncer: NullPool evita conflitos de loop e conexões órfãs
    engine = create_async_engine(
        DATABASE_URL,
        echo=False,
        future=True,
        poolclass=NullPool,
        connect_args=CONNECT_ARGS,
    )

else:
    engine = create_async_engine(
        DATABASE_URL,
        echo=False,
        future=True,
        pool_size=10,
        max_overflow=10,
        pool_pre_ping=True,
        connect_args=CONNECT_ARGS,
    )


# Session factory do SQLAlchemy 2.0 (expire_on_commit=False é obrigatório em async)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autoflush=False,
    expire_on_commit=False,
)


# --- Contexto de usuário (multi-tenant) ---------------------------------------
# A sessão carrega `session.info["usuario_id"]`. Esse valor é:
#  1) publicado no PostgreSQL a cada transação (`app.usuario_id`), usado pelas
#     políticas de Row-Level Security como 2ª camada de isolamento;
#  2) usado para preencher `usuario_id` de qualquer registro novo, impedindo
#     inserts sem dono.
@event.listens_for(Session, "after_begin")
def _publicar_usuario_no_postgres(session, transaction, connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    uid = session.info.get("usuario_id")
    connection.execute(
        text("SELECT set_config('app.usuario_id', :v, true)"),
        {"v": str(uid) if uid else ""},
    )


@event.listens_for(Session, "before_flush")
def _atribuir_dono_aos_novos(session, flush_context, instances) -> None:
    uid = session.info.get("usuario_id")
    if not uid:
        return
    for obj in session.new:
        if hasattr(obj, "usuario_id") and getattr(obj, "usuario_id", None) is None:
            obj.usuario_id = uid


class Base(DeclarativeBase):
    """Classe base declarativa do SQLAlchemy 2.0."""
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency Provider de sessão assíncrona para os Routers do FastAPI."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
