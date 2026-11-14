"""migração dos dados do dono, contracheque -> rendas, NOT NULL e RLS

Revision ID: 0003
Revises: 0002
"""
import os
import uuid
from datetime import date
from decimal import Decimal
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.security import gerar_hash_senha

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABELAS_ESTRITAS_RLS = [
    "cartoes_credito",
    "faturas_cartao",
    "transacoes",
    "lancamentos_recorrentes",
    "emprestimos",
    "rendas",
    "importacoes",
]


def upgrade() -> None:
    conn = op.get_bind()

    owner_email = os.getenv("OWNER_EMAIL", "bruno@prumo.app").strip().lower()
    owner_nome = os.getenv("OWNER_NAME", "Bruno Uchôa").strip()
    owner_password = os.getenv("OWNER_PASSWORD", "Prumo@2026!")

    # 1. Cria (ou obtém) a conta do usuário dono dos dados legados
    row = conn.execute(
        sa.text("SELECT id FROM usuarios WHERE email = :e"), {"e": owner_email}
    ).first()
    if row:
        owner_id = row[0]
    else:
        owner_id = uuid.uuid4()
        senha_hash = gerar_hash_senha(owner_password)
        conn.execute(
            sa.text(
                """
                INSERT INTO usuarios (id, email, senha_hash, nome, ativo, email_verificado)
                VALUES (:id, :email, :senha_hash, :nome, true, true)
                """
            ),
            {
                "id": owner_id,
                "email": owner_email,
                "senha_hash": senha_hash,
                "nome": owner_nome,
            },
        )
        conn.execute(
            sa.text(
                """
                INSERT INTO perfis (usuario_id, nome_exibicao, moeda, fuso, onboarding_concluido)
                VALUES (:uid, :nome, 'BRL', 'America/Sao_Paulo', true)
                """
            ),
            {"uid": owner_id, "nome": owner_nome.split()[0]},
        )
        # Vincula o dono ao plano PRO (id=2)
        conn.execute(
            sa.text(
                """
                INSERT INTO assinaturas (usuario_id, plano_id, status)
                VALUES (:uid, 2, 'ATIVA')
                """
            ),
            {"uid": owner_id},
        )

    # 2. Atribui usuario_id = owner_id em todas as linhas existentes
    for tabela in [
        "cartoes_credito",
        "faturas_cartao",
        "transacoes",
        "lancamentos_recorrentes",
        "emprestimos",
    ]:
        conn.execute(
            sa.text(f"UPDATE {tabela} SET usuario_id = :uid WHERE usuario_id IS NULL"),
            {"uid": owner_id},
        )

    conn.execute(
        sa.text(
            "UPDATE categorias SET usuario_id = :uid WHERE sistema = false AND usuario_id IS NULL"
        ),
        {"uid": owner_id},
    )

    # 3. Migra Contracheque / Receita Recorrente para a nova tabela `rendas`
    rec_receitas = conn.execute(
        sa.text(
            "SELECT id, descricao, valor, dia_vencimento, data_inicio FROM lancamentos_recorrentes WHERE tipo = 'RECEITA'"
        )
    ).fetchall()

    if rec_receitas:
        for rec_id, desc, valor, dia_venc, dt_inicio in rec_receitas:
            descricao_limpa = (
                "Salário Líquido"
                if "contracheque" in (desc or "").lower()
                else (desc or "Renda Fixa")
            )
            res = conn.execute(
                sa.text(
                    """
                    INSERT INTO rendas (usuario_id, descricao, valor, tipo, dia_recebimento, data_inicio, ativo)
                    VALUES (:uid, :desc, :valor, 'FIXA', :dia, :dt_ini, true)
                    RETURNING id
                    """
                ),
                {
                    "uid": owner_id,
                    "desc": descricao_limpa,
                    "valor": valor,
                    "dia": dia_venc or 5,
                    "dt_ini": dt_inicio or date(2026, 1, 1),
                },
            )
            renda_id = res.scalar_one()
            conn.execute(
                sa.text(
                    """
                    UPDATE transacoes
                    SET origem_renda_id = :renda_id, origem_recorrente_id = NULL
                    WHERE origem_recorrente_id = :rec_id
                    """
                ),
                {"renda_id": renda_id, "rec_id": rec_id},
            )
        conn.execute(
            sa.text("DELETE FROM lancamentos_recorrentes WHERE tipo = 'RECEITA'")
        )
    else:
        # Fallback: calcula direto de rubricas_contracheque caso exista
        has_rubricas = conn.execute(
            sa.text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'rubricas_contracheque')"
            )
        ).scalar()
        if has_rubricas:
            liq = conn.execute(
                sa.text(
                    """
                    SELECT COALESCE(SUM(CASE WHEN natureza::text = 'PROVENTO' THEN valor ELSE -valor END), 0)
                    FROM rubricas_contracheque WHERE ativo = true
                    """
                )
            ).scalar()
            if liq and Decimal(str(liq)) > 0:
                conn.execute(
                    sa.text(
                        """
                        INSERT INTO rendas (usuario_id, descricao, valor, tipo, dia_recebimento, data_inicio, ativo)
                        VALUES (:uid, 'Salário Líquido', :valor, 'FIXA', 5, :dt_ini, true)
                        """
                    ),
                    {"uid": owner_id, "valor": liq, "dt_ini": date(2026, 1, 1)},
                )

    # Remove tabela legada de contracheque e seu enum
    op.execute("DROP TABLE IF EXISTS rubricas_contracheque CASCADE")
    op.execute("DROP TYPE IF EXISTS naturezarubrica")

    # Realinha sequences
    for tab in ("rendas", "assinaturas", "planos"):
        op.execute(
            f"SELECT setval(pg_get_serial_sequence('{tab}','id'), COALESCE((SELECT MAX(id) FROM {tab}),1))"
        )

    # 4. Torna usuario_id NOT NULL nas tabelas estritas de dados do usuário
    for tabela in TABELAS_ESTRITAS_RLS:
        op.alter_column(tabela, "usuario_id", existing_type=sa.Uuid(), nullable=False)

    # 5. Habilita Row-Level Security (RLS) como segunda linha de defesa
    for tabela in TABELAS_ESTRITAS_RLS:
        op.execute(f"ALTER TABLE {tabela} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS isolamento_usuario_{tabela} ON {tabela}")
        op.execute(
            f"""
            CREATE POLICY isolamento_usuario_{tabela} ON {tabela}
            USING (usuario_id = NULLIF(current_setting('app.usuario_id', true), '')::uuid)
            WITH CHECK (usuario_id = NULLIF(current_setting('app.usuario_id', true), '')::uuid)
            """
        )

    op.execute("ALTER TABLE categorias ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS isolamento_usuario_categorias ON categorias")
    op.execute(
        """
        CREATE POLICY isolamento_usuario_categorias ON categorias
        FOR SELECT
        USING (sistema = true OR usuario_id = NULLIF(current_setting('app.usuario_id', true), '')::uuid)
        """
    )
    op.execute("DROP POLICY IF EXISTS escrita_usuario_categorias ON categorias")
    op.execute(
        """
        CREATE POLICY escrita_usuario_categorias ON categorias
        FOR ALL
        USING (sistema = false AND usuario_id = NULLIF(current_setting('app.usuario_id', true), '')::uuid)
        WITH CHECK (sistema = false AND usuario_id = NULLIF(current_setting('app.usuario_id', true), '')::uuid)
        """
    )

    # Garante permissões ao papel prumo_app caso exista
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'prumo_app') THEN
            GRANT USAGE ON SCHEMA public TO prumo_app;
            GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO prumo_app;
            GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO prumo_app;
          END IF;
        END $$;
        """
    )


def downgrade() -> None:
    raise NotImplementedError("Downgrade não suportado para 0003.")
