from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import UsuarioMixin
from app.models.transacao import Categoria, TipoTransacao


class LancamentoRecorrente(UsuarioMixin, Base):
    """
    Constantes Financeiras do Perfil do Usuário (ex: Salário, Aluguel, Internet, Assinaturas).
    São materializadas automaticamente em todos os meses (atuais e futuros) sem necessidade
    de lançamento manual a cada mês.
    """
    __tablename__ = "lancamentos_recorrentes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    descricao: Mapped[str] = mapped_column(String(150), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    dia_vencimento: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    tipo: Mapped[TipoTransacao] = mapped_column(Enum(TipoTransacao, native_enum=False, length=20), nullable=False)
    categoria_id: Mapped[int] = mapped_column(
        ForeignKey("categorias.id", ondelete="RESTRICT"), nullable=False
    )
    cartao_credito_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("cartoes_credito.id", ondelete="CASCADE"), nullable=True
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    data_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    categoria: Mapped["Categoria"] = relationship("Categoria", lazy="joined")
