from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EmprestimoBase(BaseModel):
    descricao: str = Field(..., min_length=2, max_length=120)
    instituicao: str = Field(default="Banco / Financiadora", max_length=80)
    saldo_devedor_inicial: Decimal = Field(..., gt=Decimal("0.00"), decimal_places=2)
    saldo_devedor_atual: Optional[Decimal] = Field(
        default=None,
        ge=Decimal("0.00"),
        decimal_places=2,
        description="Se omitido em um empréstimo em andamento, é calculado automaticamente a partir das parcelas restantes",
    )
    taxa_juros_mensal: Decimal = Field(
        ...,
        gt=Decimal("0.000000"),
        le=Decimal("1.000000"),
        description="Taxa de juros mensal em decimal (ex: 0.015 para 1,5% a.m.)",
    )
    prazo_total: int = Field(..., gt=0)
    parcelas_pagas: int = Field(
        default=0,
        ge=0,
        description="Quantidade de parcelas já pagas até o momento (para empréstimos em andamento)",
    )
    valor_parcela: Optional[Decimal] = Field(
        default=None,
        gt=Decimal("0.00"),
        decimal_places=2,
        description="Se omitido, é calculado automaticamente pela fórmula da Tabela Price",
    )
    dia_vencimento: int = Field(default=10, ge=1, le=31)
    descontado_em_folha: bool = Field(
        default=False,
        description="Se True (ex: Consignado), a parcela já vem descontada no contracheque e não entra no extrato mensal",
    )
    data_contratacao: date

    @model_validator(mode="after")
    def validar_parcelas_pagas(self) -> "EmprestimoBase":
        if self.parcelas_pagas >= self.prazo_total:
            raise ValueError(
                "O número de parcelas já pagas deve ser menor que o prazo total do contrato."
            )
        return self


class EmprestimoCreate(EmprestimoBase):
    pass


class EmprestimoUpdate(BaseModel):
    """Schema de atualização parcial (PATCH) para Empréstimos."""
    descricao: Optional[str] = Field(default=None, min_length=2, max_length=120)
    instituicao: Optional[str] = Field(default=None, max_length=80)
    saldo_devedor_inicial: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    saldo_devedor_atual: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    taxa_juros_mensal: Optional[Decimal] = Field(default=None, gt=Decimal("0.000000"))
    prazo_total: Optional[int] = Field(default=None, gt=0)
    parcelas_pagas: Optional[int] = Field(default=None, ge=0)
    valor_parcela: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    dia_vencimento: Optional[int] = Field(default=None, ge=1, le=31)
    descontado_em_folha: Optional[bool] = None


class EmprestimoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    descricao: str
    instituicao: str
    saldo_devedor_inicial: Decimal
    saldo_devedor_atual: Decimal
    taxa_juros_mensal: Decimal
    prazo_total: int
    parcelas_pagas: int
    parcelas_restantes: int
    parcela_atual_numero: int
    percentual_concluido: Decimal
    valor_parcela: Decimal
    dia_vencimento: int
    descontado_em_folha: bool = False
    data_contratacao: date
    criado_em: datetime


class SimulacaoAmortizacaoRequest(BaseModel):
    valor_aporte: Decimal = Field(
        ...,
        gt=Decimal("0.00"),
        description="Valor do aporte extraordinário para abater 100% no saldo devedor principal",
    )


class SimulacaoAmortizacaoResponse(BaseModel):
    emprestimo_id: int
    valor_aporte: Decimal
    parcelas_ja_pagas: int
    parcela_atual_numero: int
    saldo_devedor_anterior: Decimal
    novo_saldo_devedor: Decimal
    parcelas_restantes_antes: int
    parcelas_restantes_depois: int
    parcelas_eliminadas: int = Field(
        ..., description="(a) Quantidade de parcelas finais eliminadas pelo aporte"
    )
    juros_economizados: Decimal = Field(
        ..., description="(b) Valor exato de juros economizados com a amortização no prazo"
    )
    quitado_integralmente: bool
