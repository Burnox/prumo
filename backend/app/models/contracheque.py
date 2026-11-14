from decimal import Decimal
import enum

from sqlalchemy import Boolean, Enum, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class NaturezaRubrica(str, enum.Enum):
    RENDIMENTO = "RENDIMENTO"
    DESCONTO = "DESCONTO"
    INFO_ADICIONAL = "INFO_ADICIONAL"


class RubricaContracheque(Base):
    """
    Modela cada linha (rubrica) do Contracheque no padrão SouGov:
    - RENDIMENTO (+): ex. SALARIO - CLT, RESSARC. ASSISTENCIA A SAUDE
    - DESCONTO (-): ex. PREVIDENCIA SOCIAL, IMPOSTO DE RENDA RETIDO FONTE, EMPREST BCO OFICIAL
    - INFO_ADICIONAL (i): ex. Base Cálculo do I.R., Depósito FGTS, Margem Consignável 30%
    """
    __tablename__ = "rubricas_contracheque"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    descricao: Mapped[str] = mapped_column(String(150), nullable=False)
    natureza: Mapped[NaturezaRubrica] = mapped_column(
        Enum(NaturezaRubrica), nullable=False, index=True
    )
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    ordem: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
