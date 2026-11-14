"""
Copia todos os dados do SQLite legado para o PostgreSQL, preservando IDs.

Uso (dentro do container da API):
    python -m scripts.copiar_sqlite_para_postgres [caminho_sqlite]

- Lê o SQLite em modo somente leitura (padrão: /app/backups/backup_pre_postgres.db).
- Esvazia as tabelas de destino (TRUNCATE ... RESTART IDENTITY CASCADE) antes de copiar.
- Respeita a ordem das FKs e realinha as sequences ao final.
- Ao final compara a contagem de linhas por tabela.
"""
import asyncio
import os
import sqlite3
import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.database import Base
from app.models import (  # noqa: F401  (registra as tabelas)
    cartao_credito,
    contracheque,
    emprestimo,
    recorrente,
    transacao,
)

SQLITE_PATH = sys.argv[1] if len(sys.argv) > 1 else "/app/backups/backup_pre_postgres.db"


def _converter(coluna, valor):
    """Converte valores do SQLite para tipos aceitos pelo asyncpg."""
    from datetime import date, datetime
    import sqlalchemy as sa

    if valor is None:
        return None
    tipo = coluna.type
    if isinstance(tipo, sa.Boolean):
        return bool(valor)
    if isinstance(tipo, sa.DateTime):
        if isinstance(valor, str):
            return datetime.fromisoformat(valor)
        return valor
    if isinstance(tipo, sa.Date):
        if isinstance(valor, str):
            return date.fromisoformat(valor[:10])
        return valor
    return valor


async def main() -> None:
    url = os.environ["DATABASE_URL"]
    engine = create_async_engine(url)
    origem = sqlite3.connect(f"file:{SQLITE_PATH}?mode=ro", uri=True)
    origem.row_factory = sqlite3.Row

    tabelas = [t for t in Base.metadata.sorted_tables]
    tabelas_sqlite = {
        r[0] for r in origem.execute("select name from sqlite_master where type='table'")
    }

    async with engine.begin() as conn:
        nomes = ", ".join(f'"{t.name}"' for t in tabelas)
        await conn.execute(text(f"TRUNCATE {nomes} RESTART IDENTITY CASCADE"))

        for tabela in tabelas:
            if tabela.name not in tabelas_sqlite:
                print(f"- {tabela.name}: ausente no SQLite, ignorada")
                continue
            cols_sqlite = {r[1] for r in origem.execute(f'pragma table_info("{tabela.name}")')}
            cols = [c for c in tabela.columns if c.name in cols_sqlite]
            linhas = origem.execute(f'select * from "{tabela.name}"').fetchall()
            registros = [
                {c.name: _converter(c, l[c.name]) for c in cols} for l in linhas
            ]
            if registros:
                await conn.execute(tabela.insert(), registros)
            print(f"- {tabela.name}: {len(registros)} linhas copiadas")

        # Realinha as sequences (IDs foram inseridos explicitamente)
        for tabela in tabelas:
            if "id" in tabela.columns and tabela.columns["id"].primary_key:
                await conn.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('\"{tabela.name}\"', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM \"{tabela.name}\"), 1), "
                        f"(SELECT COUNT(*) > 0 FROM \"{tabela.name}\"))"
                    )
                )

    # Verificação de contagens
    print("\nVerificação (SQLite × PostgreSQL):")
    ok = True
    async with engine.connect() as conn:
        for tabela in tabelas:
            if tabela.name not in tabelas_sqlite:
                continue
            n_src = origem.execute(f'select count(*) from "{tabela.name}"').fetchone()[0]
            n_dst = (await conn.execute(text(f'select count(*) from "{tabela.name}"'))).scalar_one()
            marca = "OK " if n_src == n_dst else "ERRO"
            ok = ok and n_src == n_dst
            print(f"  [{marca}] {tabela.name}: {n_src} × {n_dst}")
    await engine.dispose()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    asyncio.run(main())
