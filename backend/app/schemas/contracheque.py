from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.contracheque import NaturezaRubrica


class RubricaContrachequeBase(BaseModel):
    descricao: str = Field(..., min_length=2, max_length=150)
    natureza: NaturezaRubrica
    valor: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2)
    ordem: int = 0
    ativo: bool = True


class RubricaContrachequeCreate(RubricaContrachequeBase):
    pass


class RubricaContrachequeUpdate(BaseModel):
    descricao: Optional[str] = Field(default=None, min_length=2, max_length=150)
    natureza: Optional[NaturezaRubrica] = None
    valor: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), decimal_places=2)
    ordem: Optional[int] = None
    ativo: Optional[bool] = None


class RubricaContrachequeRead(RubricaContrachequeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ContrachequeResumoResponse(BaseModel):
    """
    Espelha exatamente a estrutura visual do Contracheque SouGov:
    - Salário Líquido (Bruto - Descontos)
    - Total Bruto (+)
    - Total Descontos (-)
    - Lista de Rendimentos, Lista de Descontos e Lista de Informações Adicionais (Bases de Cálculo)
    """
    salario_bruto: Decimal
    total_descontos: Decimal
    salario_liquido: Decimal
    dia_pagamento: int = 5
    rendimentos: list[RubricaContrachequeRead]
    descontos: list[RubricaContrachequeRead]
    informacoes_adicionais: list[RubricaContrachequeRead]
