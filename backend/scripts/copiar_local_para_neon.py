"""
Copia todos os dados do PostgreSQL local para o PostgreSQL Neon na Vercel,
preservando UUIDs/IDs, usuários, rendas, cartões, transações e empréstimos.

Uso (dentro do container `financa_api` ou no host com `backend/` no PYTHONPATH):
    python -m scripts.copiar_local_para_neon "postgresql://..."

Ou definindo a variável de ambiente NEON_DATABASE_URL:
    NEON_DATABASE_URL="postgresql://..." python -m scripts.copiar_local_para_neon
"""
import asyncio
import os
from pathlib import Path
import sys

from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import Base, normalizar_database_url
import app.models  # noqa: F401


def _garantir_schema_destino(neon_raw_url: str) -> None:
    alembic_ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = AlembicConfig(str(alembic_ini))
    os.environ["DATABASE_ADMIN_URL"] = neon_raw_url
    alembic_command.upgrade(cfg, "head")


async def copiar_dados(source_raw: str, dest_raw: str) -> bool:
    src_url, src_args = normalizar_database_url(source_raw)
    dst_url, dst_args = normalizar_database_url(dest_raw)

    src_engine = create_async_engine(src_url, poolclass=NullPool, connect_args=src_args)
    dst_engine = create_async_engine(dst_url, poolclass=NullPool, connect_args=dst_args)

    tabelas = [t for t in Base.metadata.sorted_tables]
    nomes_truncate = ", ".join(f'"{t.name}"' for t in tabelas)

    async with src_engine.connect() as src_conn:
        dados_por_tabela: dict[str, list[dict]] = {}
        for tabela in tabelas:
            res = await src_conn.execute(tabela.select())
            dados_por_tabela[tabela.name] = [dict(row._mapping) for row in res.fetchall()]

    async with dst_engine.begin() as dst_conn:
        await dst_conn.execute(text(f"TRUNCATE {nomes_truncate} RESTART IDENTITY CASCADE"))

        for tabela in tabelas:
            registros = dados_por_tabela[tabela.name]
            if registros:
                await dst_conn.execute(tabela.insert(), registros)
            print(f"- {tabela.name}: {len(registros)} linha(s) copiada(s)")

        for tabela in tabelas:
            if "id" in tabela.columns and tabela.columns["id"].primary_key:
                tipo_col = str(tabela.columns["id"].type).upper()
                if "INT" in tipo_col:
                    await dst_conn.execute(
                        text(
                            f"SELECT setval(pg_get_serial_sequence('\"{tabela.name}\"', 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM \"{tabela.name}\"), 1), "
                            f"(SELECT COUNT(*) > 0 FROM \"{tabela.name}\"))"
                        )
                    )

    print("\nVerificação (Origem Local × Destino Neon):")
    tudo_ok = True
    async with dst_engine.connect() as dst_conn:
        for tabela in tabelas:
            n_src = len(dados_por_tabela[tabela.name])
            n_dst = (
                await dst_conn.execute(text(f'SELECT COUNT(*) FROM "{tabela.name}"'))
            ).scalar_one()
            marca = "OK  " if n_src == n_dst else "ERRO"
            tudo_ok = tudo_ok and (n_src == n_dst)
            print(f"  [{marca}] {tabela.name}: {n_src} × {n_dst}")

    await src_engine.dispose()
    await dst_engine.dispose()
    return tudo_ok


def main() -> None:
    dest_raw = sys.argv[1] if len(sys.argv) > 1 else os.getenv("NEON_DATABASE_URL", "")
    if not dest_raw:
        print(
            "Erro: informe a URL do Neon Postgres como argumento ou na variável NEON_DATABASE_URL.",
            file=sys.stderr,
        )
        sys.exit(1)

    source_raw = (
        os.getenv("SOURCE_DATABASE_URL")
        or os.getenv("DATABASE_ADMIN_URL")
        or os.getenv("DATABASE_URL")
    )
    if not source_raw:
        print(
            "Erro: defina SOURCE_DATABASE_URL, DATABASE_ADMIN_URL ou DATABASE_URL para o banco local.",
            file=sys.stderr,
        )
        sys.exit(1)

    print("1/2 Aplicando migrações Alembic no banco Neon...")
    _garantir_schema_destino(dest_raw)

    print("2/2 Copiando registros do banco local para o Neon...")
    ok = asyncio.run(copiar_dados(source_raw, dest_raw))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
