"""campos completos de emprestimo (valor liberado, CET, taxas anuais e proxima parcela)

Revision ID: 0004
Revises: 0003
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "emprestimos",
        sa.Column("valor_liberado", sa.Numeric(precision=14, scale=2), nullable=True),
    )
    op.add_column(
        "emprestimos",
        sa.Column("taxa_juros_anual", sa.Numeric(precision=8, scale=6), nullable=True),
    )
    op.add_column(
        "emprestimos",
        sa.Column("cet_mensal", sa.Numeric(precision=8, scale=6), nullable=True),
    )
    op.add_column(
        "emprestimos",
        sa.Column("cet_anual", sa.Numeric(precision=8, scale=6), nullable=True),
    )
    op.add_column(
        "emprestimos",
        sa.Column("data_proxima_parcela", sa.Date(), nullable=True),
    )

    # Atualiza automaticamente o contrato consignado real caso exista na base legada/migrada
    op.execute(
        """
        UPDATE emprestimos
        SET valor_liberado = 42412.97,
            saldo_devedor_inicial = 45934.04,
            saldo_devedor_atual = 29370.10,
            valor_parcela = 1514.40,
            parcelas_pagas = 20,
            taxa_juros_mensal = 0.017800,
            taxa_juros_anual = 0.235800,
            cet_mensal = 0.022000,
            cet_anual = 0.298100,
            data_proxima_parcela = DATE '2027-01-01',
            dia_vencimento = 1
        WHERE prazo_total = 44
          AND data_contratacao = DATE '2025-04-01'
          AND ABS(saldo_devedor_inicial - 42412.97) < 1.00
        """
    )

    # Preenche registros existentes que ainda não possuem os novos campos
    op.execute(
        """
        UPDATE emprestimos
        SET valor_liberado = COALESCE(valor_liberado, saldo_devedor_inicial),
            taxa_juros_anual = ROUND(
                CAST(POWER(1.0 + CAST(taxa_juros_mensal AS DOUBLE PRECISION), 12) - 1.0 AS NUMERIC),
                6
            ),
            cet_mensal = COALESCE(cet_mensal, taxa_juros_mensal),
            cet_anual = ROUND(
                CAST(POWER(1.0 + CAST(COALESCE(cet_mensal, taxa_juros_mensal) AS DOUBLE PRECISION), 12) - 1.0 AS NUMERIC),
                6
            )
        WHERE taxa_juros_anual IS NULL
        """
    )


def downgrade() -> None:
    op.drop_column("emprestimos", "data_proxima_parcela")
    op.drop_column("emprestimos", "cet_anual")
    op.drop_column("emprestimos", "cet_mensal")
    op.drop_column("emprestimos", "taxa_juros_anual")
    op.drop_column("emprestimos", "valor_liberado")
