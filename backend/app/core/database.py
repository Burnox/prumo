from collections.abc import AsyncGenerator
import os
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+asyncpg://prumo:prumo@localhost:5432/prumo"
)

_IS_SQLITE = DATABASE_URL.startswith("sqlite")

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

else:
    engine = create_async_engine(
        DATABASE_URL,
        echo=False,
        future=True,
        pool_size=10,
        max_overflow=10,
        pool_pre_ping=True,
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
