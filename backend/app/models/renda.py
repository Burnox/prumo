import enum
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Enum, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UsuarioMixin


class TipoRenda(str, enum.Enum):
    FIXA = "FIXA"          # materializada como receita todo mês
    VARIAVEL = "VARIAVEL"  # apenas informativa (estimativa); receita é lançada manualmente


class Renda(UsuarioMixin, Base):
    """Fonte de renda informada pelo usuário (substitui o antigo Contracheque)."""

    __tablename__ = "rendas"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    descricao: Mapped[str] = mapped_column(String(120), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    tipo: Mapped[TipoRenda] = mapped_column(
        Enum(TipoRenda, native_enum=False, length=20), default=TipoRenda.FIXA, nullable=False
    )
    dia_recebimento: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    data_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    data_fim: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
