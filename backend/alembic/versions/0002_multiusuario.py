"""multiusuário: usuarios, perfis, rendas, planos, usuario_id nas tabelas, enums -> varchar

Revision ID: 0002
Revises: 0001
"""
import os
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABELAS_DADOS = [
    "cartoes_credito",
    "faturas_cartao",
    "transacoes",
    "lancamentos_recorrentes",
    "emprestimos",
]

CATEGORIAS_SISTEMA = [
    ("Salário & Renda", "💰"),
    ("Moradia & Contas", "🏠"),
    ("Supermercado", "🛒"),
    ("Restaurantes & iFood", "🍔"),
    ("Transporte & Combustível", "🚗"),
    ("Lazer & Viagens", "🎉"),
    ("Assinaturas & Streaming", "📺"),
    ("Saúde & Farmácia", "💊"),
    ("Educação", "📚"),
]


def upgrade() -> None:
    uuid_t = sa.Uuid()
    ts = sa.DateTime(timezone=True)

    # ---------------- Novas tabelas ----------------
    op.create_table(
        "usuarios",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("senha_hash", sa.String(255), nullable=True),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("ativo", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("email_verificado", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("criado_em", ts, nullable=False, server_default=sa.text("now()")),
        sa.Column("atualizado_em", ts, nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_usuarios_email", "usuarios", ["email"], unique=True)

    op.create_table(
        "perfis",
        sa.Column("usuario_id", uuid_t, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("nome_exibicao", sa.String(80)),
        sa.Column("telefone", sa.String(30)),
        sa.Column("data_nascimento", sa.Date),
        sa.Column("moeda", sa.String(3), nullable=False, server_default="BRL"),
        sa.Column("fuso", sa.String(50), nullable=False, server_default="America/Sao_Paulo"),
        sa.Column("onboarding_concluido", sa.Boolean, nullable=False, server_default=sa.false()),
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("usuario_id", uuid_t, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expira_em", ts, nullable=False),
        sa.Column("revogado_em", ts),
        sa.Column("user_agent", sa.String(255)),
        sa.Column("criado_em", ts, nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_refresh_tokens_usuario_id", "refresh_tokens", ["usuario_id"])

    op.create_table(
        "tokens_conta",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("usuario_id", uuid_t, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expira_em", ts, nullable=False),
        sa.Column("usado_em", ts),
        sa.Column("criado_em", ts, nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_tokens_conta_usuario_id", "tokens_conta", ["usuario_id"])
    op.create_check_constraint(
        "ck_tokens_conta_tipo", "tokens_conta", "tipo IN ('VERIFICAR_EMAIL','RESET_SENHA')"
    )

    op.create_table(
        "planos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("codigo", sa.String(20), nullable=False, unique=True),
        sa.Column("nome", sa.String(60), nullable=False),
        sa.Column("preco_mensal", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("limites", postgresql.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.create_table(
        "assinaturas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("usuario_id", uuid_t, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plano_id", sa.Integer, sa.ForeignKey("planos.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="ATIVA"),
        sa.Column("inicio", ts, nullable=False, server_default=sa.text("now()")),
        sa.Column("fim", ts),
        sa.Column("provedor_ref", sa.String(120)),
    )
    op.create_index("ix_assinaturas_usuario_id", "assinaturas", ["usuario_id"])
    op.create_check_constraint(
        "ck_assinaturas_status", "assinaturas", "status IN ('ATIVA','CANCELADA','EXPIRADA')"
    )

    op.create_table(
        "rendas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("usuario_id", uuid_t, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=True),
        sa.Column("descricao", sa.String(120), nullable=False),
        sa.Column("valor", sa.Numeric(12, 2), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False, server_default="FIXA"),
        sa.Column("dia_recebimento", sa.Integer, nullable=False, server_default="5"),
        sa.Column("data_inicio", sa.Date, nullable=False),
        sa.Column("data_fim", sa.Date),
        sa.Column("ativo", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("criado_em", ts, nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_rendas_id", "rendas", ["id"])
    op.create_index("ix_rendas_usuario_id", "rendas", ["usuario_id"])
    op.create_check_constraint("ck_rendas_tipo", "rendas", "tipo IN ('FIXA','VARIAVEL')")
    op.create_check_constraint("ck_rendas_valor", "rendas", "valor > 0")
    op.create_check_constraint(
        "ck_rendas_dia", "rendas", "dia_recebimento BETWEEN 1 AND 31"
    )

    op.create_table(
        "importacoes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("usuario_id", uuid_t, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("nome_arquivo", sa.String(255)),
        sa.Column("criado_em", ts, nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_importacoes_usuario_id", "importacoes", ["usuario_id"])
    op.create_index("ix_importacoes_criado_em", "importacoes", ["criado_em"])

    # ---------------- Enums nativos -> VARCHAR ----------------
    op.execute("ALTER TABLE transacoes ALTER COLUMN tipo TYPE VARCHAR(20) USING tipo::text")
    op.execute("ALTER TABLE lancamentos_recorrentes ALTER COLUMN tipo TYPE VARCHAR(20) USING tipo::text")
    op.execute("ALTER TABLE faturas_cartao ALTER COLUMN status TYPE VARCHAR(20) USING status::text")
    op.execute("DROP TYPE IF EXISTS tipotransacao")
    op.execute("DROP TYPE IF EXISTS statusfatura")
    for tabela in ("transacoes", "lancamentos_recorrentes"):
        op.create_check_constraint(
            f"ck_{tabela}_tipo", tabela, "tipo IN ('RECEITA','DESPESA_FIXA','DESPESA_VARIAVEL')"
        )
    op.create_check_constraint(
        "ck_faturas_cartao_status", "faturas_cartao", "status IN ('ABERTA','FECHADA','PAGA')"
    )

    # ---------------- usuario_id nas tabelas existentes (nullable por ora) ----------------
    for tabela in TABELAS_DADOS:
        op.add_column(tabela, sa.Column("usuario_id", uuid_t, nullable=True))
        op.create_foreign_key(
            f"fk_{tabela}_usuario", tabela, "usuarios", ["usuario_id"], ["id"], ondelete="CASCADE"
        )
        op.create_index(f"ix_{tabela}_usuario_id", tabela, ["usuario_id"])

    op.add_column("transacoes", sa.Column("origem_renda_id", sa.Integer, nullable=True))
    op.create_foreign_key(
        "fk_transacoes_renda", "transacoes", "rendas", ["origem_renda_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_transacoes_origem_renda_id", "transacoes", ["origem_renda_id"])
    op.create_index(
        "ix_transacoes_usuario_data", "transacoes", ["usuario_id", "data_competencia"]
    )

    # ---------------- Categorias: padrão do sistema + por usuário ----------------
    op.add_column("categorias", sa.Column("usuario_id", uuid_t, nullable=True))
    op.add_column(
        "categorias", sa.Column("sistema", sa.Boolean, nullable=False, server_default=sa.false())
    )
    op.create_foreign_key(
        "fk_categorias_usuario", "categorias", "usuarios", ["usuario_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index("ix_categorias_usuario_id", "categorias", ["usuario_id"])
    op.execute("ALTER TABLE categorias DROP CONSTRAINT IF EXISTS categorias_nome_key")

    conn = op.get_bind()
    for nome, icone in CATEGORIAS_SISTEMA:
        existe = conn.execute(
            sa.text("SELECT id FROM categorias WHERE nome = :n"), {"n": nome}
        ).first()
        if existe:
            conn.execute(
                sa.text("UPDATE categorias SET sistema = true, usuario_id = NULL WHERE id = :i"),
                {"i": existe[0]},
            )
        else:
            conn.execute(
                sa.text("INSERT INTO categorias (nome, icone, sistema) VALUES (:n, :i, true)"),
                {"n": nome, "i": icone},
            )
    op.execute(
        "CREATE UNIQUE INDEX uq_categoria_sistema_nome ON categorias (lower(nome)) WHERE usuario_id IS NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_categoria_usuario_nome ON categorias (usuario_id, lower(nome)) WHERE usuario_id IS NOT NULL"
    )
    # Realinha a sequence após inserts/cópias
    op.execute(
        "SELECT setval(pg_get_serial_sequence('categorias','id'), COALESCE((SELECT MAX(id) FROM categorias),1))"
    )

    # ---------------- Planos ----------------
    op.execute(
        """
        INSERT INTO planos (id, codigo, nome, preco_mensal, limites) VALUES
        (1, 'FREE', 'Gratuito', 0,
         '{"max_cartoes": 1, "max_importacoes_mes": 5, "simulador_amortizacao": false}'::jsonb),
        (2, 'PRO', 'Pro', 0,
         '{"max_cartoes": null, "max_importacoes_mes": null, "simulador_amortizacao": true}'::jsonb)
        """
    )

    # ---------------- Papel restrito da aplicação (sujeito a RLS) ----------------
    senha = os.environ.get("APP_DB_PASSWORD")
    if senha:
        senha_sql = senha.replace("'", "''")
        op.execute(
            f"""
            DO $$
            BEGIN
              IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'prumo_app') THEN
                CREATE ROLE prumo_app LOGIN PASSWORD '{senha_sql}';
              ELSE
                ALTER ROLE prumo_app WITH LOGIN PASSWORD '{senha_sql}';
              END IF;
            END $$;
            """
        )
        op.execute("GRANT USAGE ON SCHEMA public TO prumo_app")
        op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO prumo_app")
        op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO prumo_app")
        op.execute(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO prumo_app"
        )
        op.execute(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO prumo_app"
        )


def downgrade() -> None:
    raise NotImplementedError("Downgrade não suportado para a migração multiusuário.")
