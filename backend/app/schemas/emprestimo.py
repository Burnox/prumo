from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EmprestimoBase(BaseModel):
    descricao: str = Field(..., min_length=2, max_length=120)
    instituicao: str = Field(default="Banco / Financiadora", max_length=80)
    valor_liberado: Optional[Decimal] = Field(
        default=None,
        gt=Decimal("0.00"),
        decimal_places=2,
        description="Valor líquido recebido na conta (sem IOF, seguros e tarifas financiadas)",
    )
    saldo_devedor_inicial: Optional[Decimal] = Field(
        default=None,
        gt=Decimal("0.00"),
        decimal_places=2,
        description="Se omitido quando valor_parcela é informado, é descoberto pelo Valor Presente do prazo total na Tabela Price",
    )
    saldo_devedor_atual: Optional[Decimal] = Field(
        default=None,
        ge=Decimal("0.00"),
        decimal_places=2,
        description="Se omitido em um empréstimo em andamento, é calculado automaticamente pelo Valor Presente das parcelas restantes",
    )
    taxa_juros_mensal: Decimal = Field(
        ...,
        gt=Decimal("0.000000"),
        le=Decimal("1.000000"),
        description="Taxa de juros mensal contratual em decimal (ex: 0.0178 para 1,78% a.m.)",
    )
    taxa_juros_anual: Optional[Decimal] = Field(
        default=None,
        gt=Decimal("0.000000"),
        le=Decimal("20.000000"),
        description="Taxa de juros anual equivalente em decimal (se omitida, calculada por (1+i)^12 - 1)",
    )
    cet_mensal: Optional[Decimal] = Field(
        default=None,
        gt=Decimal("0.000000"),
        le=Decimal("1.000000"),
        description="Custo Efetivo Total mensal em decimal (ex: 0.0220 para 2,20% a.m.)",
    )
    cet_anual: Optional[Decimal] = Field(
        default=None,
        gt=Decimal("0.000000"),
        le=Decimal("20.000000"),
        description="Custo Efetivo Total anual em decimal (ex: 0.2981 para 29,81% a.a.)",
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
    data_proxima_parcela: Optional[date] = Field(
        default=None,
        description="Data de vencimento da próxima parcela em aberto",
    )

    @model_validator(mode="after")
    def validar_regras_contrato(self) -> "EmprestimoBase":
        if self.parcelas_pagas >= self.prazo_total:
            raise ValueError(
                "O número de parcelas já pagas deve ser menor que o prazo total do contrato."
            )
        if self.saldo_devedor_inicial is None and self.valor_parcela is None:
            raise ValueError(
                "Informe o Valor da Parcela ou o Valor Total do Empréstimo para calcular o contrato."
            )
        if (
            self.valor_liberado is not None
            and self.saldo_devedor_inicial is not None
            and self.valor_liberado > self.saldo_devedor_inicial
        ):
            raise ValueError(
                "O Valor Total do Empréstimo (com IOF/encargos) não pode ser menor que o Valor Liberado líquido."
            )
        if self.cet_mensal is not None and self.cet_mensal < self.taxa_juros_mensal:
            raise ValueError(
                "O CET mensal não pode ser menor que a taxa de juros mensal contratual."
            )
        return self


class EmprestimoCreate(EmprestimoBase):
    pass


class EmprestimoUpdate(BaseModel):
    """Schema de atualização parcial (PATCH) para Empréstimos."""
    descricao: Optional[str] = Field(default=None, min_length=2, max_length=120)
    instituicao: Optional[str] = Field(default=None, max_length=80)
    valor_liberado: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"), decimal_places=2)
    saldo_devedor_inicial: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"), decimal_places=2)
    saldo_devedor_atual: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), decimal_places=2)
    taxa_juros_mensal: Optional[Decimal] = Field(default=None, gt=Decimal("0.000000"), le=Decimal("1.000000"))
    taxa_juros_anual: Optional[Decimal] = Field(default=None, gt=Decimal("0.000000"), le=Decimal("20.000000"))
    cet_mensal: Optional[Decimal] = Field(default=None, gt=Decimal("0.000000"), le=Decimal("1.000000"))
    cet_anual: Optional[Decimal] = Field(default=None, gt=Decimal("0.000000"), le=Decimal("20.000000"))
    prazo_total: Optional[int] = Field(default=None, gt=0)
    parcelas_pagas: Optional[int] = Field(default=None, ge=0)
    valor_parcela: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"), decimal_places=2)
    dia_vencimento: Optional[int] = Field(default=None, ge=1, le=31)
    descontado_em_folha: Optional[bool] = None
    data_contratacao: Optional[date] = None
    data_proxima_parcela: Optional[date] = None
    recalcular_automaticamente: bool = False


class EmprestimoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    descricao: str
    instituicao: str
    valor_liberado: Optional[Decimal] = None
    saldo_devedor_inicial: Decimal
    saldo_devedor_atual: Decimal
    iof_encargos_financiados: Decimal
    percentual_iof_encargos: Decimal
    taxa_juros_mensal: Decimal
    taxa_juros_anual: Optional[Decimal] = None
    cet_mensal: Optional[Decimal] = None
    cet_anual: Optional[Decimal] = None
    prazo_total: int
    parcelas_pagas: int
    parcelas_restantes: int
    parcela_atual_numero: int
    percentual_concluido: Decimal
    valor_parcela: Decimal
    total_contratado_nominal: Decimal
    total_ja_pago: Decimal
    total_nominal_restante: Decimal
    juros_futuros_restantes: Decimal
    dia_vencimento: int
    descontado_em_folha: bool = False
    data_contratacao: date
    data_proxima_parcela: Optional[date] = None
    criado_em: datetime


class SimulacaoAmortizacaoRequest(BaseModel):
    valor_aporte: Optional[Decimal] = Field(
        default=None,
        gt=Decimal("0.00"),
        description="Valor do aporte extraordinário para abater 100% no saldo devedor principal",
    )
    quantidade_parcelas_antecipar: Optional[int] = Field(
        default=None,
        ge=1,
        description="Quantidade de parcelas finais (de trás pra frente) a quitar antecipadamente",
    )
    modalidade: Literal["REDUZIR_PRAZO", "REDUZIR_PARCELA"] = Field(
        default="REDUZIR_PRAZO",
        description="Efeito da amortização extraordinária: reduzir prazo (eliminar últimas parcelas) ou reduzir valor da parcela",
    )

    @model_validator(mode="after")
    def validar_entrada_simulacao(self) -> "SimulacaoAmortizacaoRequest":
        if self.valor_aporte is None and self.quantidade_parcelas_antecipar is None:
            raise ValueError(
                "Informe valor_aporte ou quantidade_parcelas_antecipar para simular a amortização."
            )
        return self


class ParcelaAntecipacaoItem(BaseModel):
    qtd_parcelas_antecipadas: int
    numero_parcela: int
    meses_ate_vencimento: int
    data_vencimento: Optional[date] = None
    valor_nominal: Decimal
    valor_presente_hoje: Decimal
    desconto_juros: Decimal
    percentual_desconto: Decimal
    custo_acumulado_ate_aqui: Decimal
    economia_acumulada_ate_aqui: Decimal


class SimulacaoAmortizacaoResponse(BaseModel):
    emprestimo_id: int
    modalidade: str
    valor_aporte: Decimal
    parcelas_ja_pagas: int
    parcela_atual_numero: int
    saldo_devedor_anterior: Decimal
    novo_saldo_devedor: Decimal
    taxa_juros_mensal_usada: Decimal
    valor_parcela_atual: Decimal
    parcelas_restantes_antes: int
    parcelas_restantes_depois: int
    parcelas_cheias_depois: int
    valor_ultima_parcela_residual: Decimal
    parcelas_eliminadas: int = Field(
        ..., description="(a) Quantidade de parcelas finais eliminadas pelo aporte"
    )
    juros_economizados: Decimal = Field(
        ..., description="(b) Valor exato de juros economizados com a amortização conforme a modalidade escolhida"
    )
    quitado_integralmente: bool
    aporte_exato_proxima_parcela_inteira: Optional[Decimal] = None
    diferenca_para_parcela_inteira: Optional[Decimal] = None
    nova_parcela_mantendo_prazo: Decimal
    reducao_mensal_parcela: Decimal
    juros_economizados_reduzindo_prazo: Decimal
    juros_economizados_mantendo_prazo: Decimal
    data_quitacao_original: Optional[date] = None
    nova_data_quitacao: Optional[date] = None
    ultimas_parcelas_vp: list[ParcelaAntecipacaoItem]


class EfetivarAmortizacaoRequest(BaseModel):
    valor_aporte: Decimal = Field(..., gt=Decimal("0.00"))
    modalidade: Literal["REDUZIR_PRAZO", "REDUZIR_PARCELA"] = Field(
        default="REDUZIR_PRAZO"
    )
