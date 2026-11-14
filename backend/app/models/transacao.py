from datetime import date, datetime
from decimal import Decimal
import enum
import uuid
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import UsuarioMixin

if TYPE_CHECKING:
    from app.models.cartao_credito import CartaoCredito, FaturaCartao


class TipoTransacao(str, enum.Enum):
    RECEITA = "RECEITA"
    DESPESA_FIXA = "DESPESA_FIXA"
    DESPESA_VARIAVEL = "DESPESA_VARIAVEL"


class StatusFatura(str, enum.Enum):
    ABERTA = "ABERTA"
    FECHADA = "FECHADA"
    PAGA = "PAGA"


class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    # usuario_id NULL + sistema=True => categoria padrão compartilhada por todos
    usuario_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=True, index=True
    )
    sistema: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    nome: Mapped[str] = mapped_column(String(80), nullable=False)
    icone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    transacoes: Mapped[list["Transacao"]] = relationship(
        "Transacao", back_populates="categoria", lazy="noload"
    )


class Transacao(UsuarioMixin, Base):
    """
    Modela Receitas, Despesas Fixas e Despesas Variáveis (à vista, parceladas ou geradas
    automaticamente por Constantes Recorrentes do Perfil e por Contratos de Empréstimo).
    """
    __tablename__ = "transacoes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    descricao: Mapped[str] = mapped_column(String(150), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    data_competencia: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    tipo: Mapped[TipoTransacao] = mapped_column(
        Enum(TipoTransacao, native_enum=False, length=20), nullable=False, index=True
    )
    efetivada: Mapped[bool] = mapped_column(default=True, nullable=False)

    categoria_id: Mapped[int] = mapped_column(
        ForeignKey("categorias.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    categoria: Mapped["Categoria"] = relationship(
        "Categoria", back_populates="transacoes", lazy="joined"
    )

    cartao_credito_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("cartoes_credito.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    fatura_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("faturas_cartao.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Metadados de Parcelamento e Origem Automática (Recorrentes / Empréstimos)
    parcela_atual: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_parcelas: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    grupo_parcelamento: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, index=True
    )
    origem_recorrente_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("lancamentos_recorrentes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    origem_renda_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("rendas.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    origem_emprestimo_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("emprestimos.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    cartao_credito: Mapped[Optional["CartaoCredito"]] = relationship(
        "CartaoCredito", back_populates="transacoes", lazy="selectin"
    )
    fatura: Mapped[Optional["FaturaCartao"]] = relationship(
        "FaturaCartao", back_populates="lancamentos", lazy="selectin"
    )

    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    @property
    def impacta_saldo_diario(self) -> bool:
        """Despesas lançadas no cartão de crédito não abatem o saldo bancário diário."""
        return self.cartao_credito_id is None and self.efetivada
