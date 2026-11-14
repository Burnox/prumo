from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, Enum, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import UsuarioMixin
from app.models.transacao import StatusFatura

if TYPE_CHECKING:
    from app.models.transacao import Transacao


class CartaoCredito(UsuarioMixin, Base):
    __tablename__ = "cartoes_credito"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    nome: Mapped[str] = mapped_column(String(80), nullable=False)
    limite_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    dia_fechamento: Mapped[int] = mapped_column(Integer, nullable=False)
    dia_vencimento: Mapped[int] = mapped_column(Integer, nullable=False)

    faturas: Mapped[list["FaturaCartao"]] = relationship(
        "FaturaCartao",
        back_populates="cartao",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    transacoes: Mapped[list["Transacao"]] = relationship(
        "Transacao",
        back_populates="cartao_credito",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class FaturaCartao(UsuarioMixin, Base):
    """
    Acumula despesas variáveis lançadas no cartão de crédito para um dado mês/ano de referência.
    """
    __tablename__ = "faturas_cartao"
    __table_args__ = (
        UniqueConstraint("cartao_id", "mes_referencia", "ano_referencia", name="uq_fatura_competencia"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    cartao_id: Mapped[int] = mapped_column(
        ForeignKey("cartoes_credito.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mes_referencia: Mapped[int] = mapped_column(Integer, nullable=False)
    ano_referencia: Mapped[int] = mapped_column(Integer, nullable=False)
    data_vencimento: Mapped[date] = mapped_column(Date, nullable=False)
    valor_acumulado: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    status: Mapped[StatusFatura] = mapped_column(
        Enum(StatusFatura, native_enum=False, length=20), default=StatusFatura.ABERTA, nullable=False
    )

    cartao: Mapped["CartaoCredito"] = relationship("CartaoCredito", back_populates="faturas")
    lancamentos: Mapped[list["Transacao"]] = relationship(
        "Transacao",
        back_populates="fatura",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
