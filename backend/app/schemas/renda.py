from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.renda import TipoRenda


class RendaBase(BaseModel):
    descricao: str = Field(..., min_length=2, max_length=120)
    valor: Decimal = Field(..., gt=Decimal("0.00"), decimal_places=2)
    tipo: TipoRenda = Field(default=TipoRenda.FIXA)
    dia_recebimento: int = Field(default=5, ge=1, le=31)
    data_inicio: date = Field(default_factory=lambda: date.today().replace(day=1))
    data_fim: Optional[date] = None
    ativo: bool = True


class RendaCreate(RendaBase):
    pass


class RendaUpdate(BaseModel):
    descricao: Optional[str] = Field(default=None, min_length=2, max_length=120)
    valor: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"), decimal_places=2)
    tipo: Optional[TipoRenda] = None
    dia_recebimento: Optional[int] = Field(default=None, ge=1, le=31)
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None
    ativo: Optional[bool] = None


class RendaRead(RendaBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    criado_em: datetime


class RendaResumoResponse(BaseModel):
    rendas: list[RendaRead]
    total_renda_fixa_mensal: Decimal
    total_renda_variavel_estimada: Decimal
    total_geral: Decimal
    quantidade_fixas_ativas: int
    quantidade_variaveis_ativas: int
