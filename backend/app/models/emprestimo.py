from datetime import date, datetime
from decimal import Decimal
from typing import Optional

import sqlalchemy as sa
from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UsuarioMixin


class Emprestimo(UsuarioMixin, Base):
    """
    Módulo de Empréstimos (Coração Matemático - Sistema Francês / Tabela Price).
    Suporta tanto empréstimos novos quanto empréstimos em andamento (`parcelas_pagas > 0`),
    diferenciando Valor Liberado (líquido recebido) de Valor Total do Empréstimo (base p/ CET e Price),
    além de Taxa Contratual (mensal/anual) e CET (mensal/anual).
    """
    __tablename__ = "emprestimos"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    descricao: Mapped[str] = mapped_column(String(120), nullable=False)
    instituicao: Mapped[str] = mapped_column(
        String(80), default="Banco / Instituição", server_default="Banco / Instituição", nullable=False
    )
    valor_liberado: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True,
        comment="Valor líquido efetivamente creditado na conta do cliente",
    )
    saldo_devedor_inicial: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        comment="Valor Total do Empréstimo (Base para CET e Tabela Price = Valor Liberado + IOF/encargos financiados)",
    )
    saldo_devedor_atual: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    taxa_juros_mensal: Mapped[Decimal] = mapped_column(
        Numeric(8, 6), nullable=False, comment="Taxa nominal/contratual mensal em decimal (ex: 0.017800 = 1.78% a.m.)"
    )
    taxa_juros_anual: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 6), nullable=True, comment="Taxa de juros anual equivalente em decimal (ex: 0.235800 = 23.58% a.a.)"
    )
    cet_mensal: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 6), nullable=True, comment="Custo Efetivo Total mensal em decimal (ex: 0.022000 = 2.20% a.m.)"
    )
    cet_anual: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 6), nullable=True, comment="Custo Efetivo Total anual em decimal (ex: 0.298100 = 29.81% a.a.)"
    )
    prazo_total: Mapped[int] = mapped_column(Integer, nullable=False)
    parcelas_pagas: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valor_parcela: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    dia_vencimento: Mapped[int] = mapped_column(Integer, default=10, server_default="10", nullable=False)
    descontado_em_folha: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa.false(), nullable=False
    )
    data_contratacao: Mapped[date] = mapped_column(Date, nullable=False)
    data_proxima_parcela: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    @property
    def parcelas_restantes(self) -> int:
        if Decimal(self.saldo_devedor_atual) <= Decimal("0.00"):
            return 0
        return max(self.prazo_total - self.parcelas_pagas, 0)

    @property
    def parcela_atual_numero(self) -> int:
        if self.parcelas_restantes == 0:
            return self.prazo_total
        return min(self.parcelas_pagas + 1, self.prazo_total)

    @property
    def percentual_concluido(self) -> Decimal:
        if self.prazo_total <= 0:
            return Decimal("0.00")
        if self.parcelas_restantes == 0:
            return Decimal("100.00")
        pct = (Decimal(self.parcelas_pagas) / Decimal(self.prazo_total)) * Decimal("100.00")
        return pct.quantize(Decimal("0.01"))

    @property
    def iof_encargos_financiados(self) -> Decimal:
        if self.valor_liberado is None:
            return Decimal("0.00")
        diff = Decimal(self.saldo_devedor_inicial) - Decimal(self.valor_liberado)
        return max(Decimal("0.00"), diff.quantize(Decimal("0.01")))

    @property
    def percentual_iof_encargos(self) -> Decimal:
        if self.valor_liberado is None or Decimal(self.valor_liberado) <= Decimal("0.00"):
            return Decimal("0.00")
        pct = (self.iof_encargos_financiados / Decimal(self.valor_liberado)) * Decimal("100.00")
        return pct.quantize(Decimal("0.01"))

    @property
    def total_contratado_nominal(self) -> Decimal:
        return (Decimal(self.valor_parcela) * Decimal(self.prazo_total)).quantize(Decimal("0.01"))

    @property
    def total_ja_pago(self) -> Decimal:
        return (Decimal(self.valor_parcela) * Decimal(self.parcelas_pagas)).quantize(Decimal("0.01"))

    @property
    def total_nominal_restante(self) -> Decimal:
        return (Decimal(self.valor_parcela) * Decimal(self.parcelas_restantes)).quantize(Decimal("0.01"))

    @property
    def juros_futuros_restantes(self) -> Decimal:
        diff = self.total_nominal_restante - Decimal(self.saldo_devedor_atual)
        return max(Decimal("0.00"), diff.quantize(Decimal("0.01")))
