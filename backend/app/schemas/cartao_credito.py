from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.transacao import StatusFatura


class FaturaCartaoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cartao_id: int
    mes_referencia: int
    ano_referencia: int
    data_vencimento: date
    valor_acumulado: Decimal
    status: StatusFatura


class CartaoCreditoBase(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)
    limite_total: Decimal = Field(..., gt=Decimal("0.00"), decimal_places=2)
    dia_fechamento: int = Field(..., ge=1, le=31)
    dia_vencimento: int = Field(..., ge=1, le=31)


class CartaoCreditoCreate(CartaoCreditoBase):
    pass


class CartaoCreditoUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=2, max_length=80)
    limite_total: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    dia_fechamento: Optional[int] = Field(default=None, ge=1, le=31)
    dia_vencimento: Optional[int] = Field(default=None, ge=1, le=31)


class CartaoCreditoRead(CartaoCreditoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    faturas: list[FaturaCartaoRead] = []
