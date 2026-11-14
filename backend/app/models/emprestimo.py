from datetime import date, datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UsuarioMixin


class Emprestimo(UsuarioMixin, Base):
    """
    Módulo de Empréstimos (Coração Matemático - Sistema Francês / Tabela Price).
    Suporta tanto empréstimos novos quanto empréstimos em andamento (`parcelas_pagas > 0`),
    contabilizando o saldo devedor e as simulações a partir da parcela atual.
    """
    __tablename__ = "emprestimos"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    descricao: Mapped[str] = mapped_column(String(120), nullable=False)
    instituicao: Mapped[str] = mapped_column(
        String(80), default="Banco / Instituição", server_default="Banco / Instituição", nullable=False
    )
    saldo_devedor_inicial: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    saldo_devedor_atual: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    taxa_juros_mensal: Mapped[Decimal] = mapped_column(
        Numeric(8, 6), nullable=False, comment="Taxa mensal em decimal (ex: 0.015000 = 1.5% a.m.)"
    )
    prazo_total: Mapped[int] = mapped_column(Integer, nullable=False)
    parcelas_pagas: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valor_parcela: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    dia_vencimento: Mapped[int] = mapped_column(Integer, default=10, server_default="10", nullable=False)
    descontado_em_folha: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa.false(), nullable=False
    )
    data_contratacao: Mapped[date] = mapped_column(Date, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    @property
    def parcelas_restantes(self) -> int:
        return max(self.prazo_total - self.parcelas_pagas, 0)

    @property
    def parcela_atual_numero(self) -> int:
        if self.parcelas_pagas >= self.prazo_total:
            return self.prazo_total
        return self.parcelas_pagas + 1

    @property
    def percentual_concluido(self) -> Decimal:
        if self.prazo_total <= 0:
            return Decimal("0.00")
        pct = (Decimal(self.parcelas_pagas) / Decimal(self.prazo_total)) * Decimal("100.00")
        return pct.quantize(Decimal("0.01"))
