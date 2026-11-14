from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.transacao import TipoTransacao


class CategoriaBase(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)
    icone: Optional[str] = Field(default=None, max_length=40)


class CategoriaCreate(CategoriaBase):
    pass


class CategoriaRead(CategoriaBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sistema: bool = False


# --- Constantes / Perfil Financeiro (Lançamentos Recorrentes Fixos) ---
class LancamentoRecorrenteBase(BaseModel):
    descricao: str = Field(..., min_length=2, max_length=150)
    valor: Decimal = Field(..., gt=Decimal("0.00"), decimal_places=2)
    dia_vencimento: int = Field(default=5, ge=1, le=31)
    tipo: TipoTransacao
    categoria_id: int
    cartao_credito_id: Optional[int] = None
    ativo: bool = True
    data_inicio: date = Field(default_factory=lambda: date.today().replace(day=1))


class LancamentoRecorrenteCreate(LancamentoRecorrenteBase):
    pass


class LancamentoRecorrenteUpdate(BaseModel):
    descricao: Optional[str] = Field(default=None, min_length=2, max_length=150)
    valor: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"), decimal_places=2)
    dia_vencimento: Optional[int] = Field(default=None, ge=1, le=31)
    tipo: Optional[TipoTransacao] = None
    categoria_id: Optional[int] = None
    cartao_credito_id: Optional[int] = None
    ativo: Optional[bool] = None


class LancamentoRecorrenteRead(LancamentoRecorrenteBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    criado_em: datetime
    categoria: Optional[CategoriaRead] = None


# --- Transações (À Vista, Parceladas e Automáticas) ---
class TransacaoBase(BaseModel):
    descricao: str = Field(..., min_length=2, max_length=150)
    valor: Decimal = Field(
        ...,
        gt=Decimal("0.00"),
        decimal_places=2,
        description="Valor da parcela ou do lançamento no mês",
    )
    data_competencia: date
    tipo: TipoTransacao
    efetivada: bool = True
    categoria_id: int
    cartao_credito_id: Optional[int] = None
    fatura_id: Optional[int] = None

    @model_validator(mode="after")
    def validar_vinculo_cartao(self) -> "TransacaoBase":
        if self.cartao_credito_id is not None and self.tipo == TipoTransacao.RECEITA:
            raise ValueError("Receitas não podem ser vinculadas a um cartão de crédito.")
        return self


class TransacaoCreate(TransacaoBase):
    total_parcelas: int = Field(
        default=1,
        ge=1,
        le=120,
        description="Total de parcelas da compra (1 = à vista; >1 = compra parcelada automática nos meses seguintes)",
    )
    parcela_inicial: int = Field(
        default=1,
        ge=1,
        le=120,
        description="Parcela atual caso seja uma compra parcelada já em andamento",
    )


class TransacaoUpdate(BaseModel):
    """Schema de atualização parcial (PATCH) usando exclude_unset=True no Pydantic V2."""
    descricao: Optional[str] = Field(default=None, min_length=2, max_length=150)
    valor: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"), decimal_places=2)
    data_competencia: Optional[date] = None
    tipo: Optional[TipoTransacao] = None
    efetivada: Optional[bool] = None
    categoria_id: Optional[int] = None
    cartao_credito_id: Optional[int] = None
    fatura_id: Optional[int] = None


class TransacaoRead(TransacaoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    impacta_saldo_diario: bool
    parcela_atual: Optional[int] = None
    total_parcelas: Optional[int] = None
    grupo_parcelamento: Optional[str] = None
    origem_recorrente_id: Optional[int] = None
    origem_emprestimo_id: Optional[int] = None
    origem_renda_id: Optional[int] = None
    criado_em: datetime
    categoria: Optional[CategoriaRead] = None


# --- Importação de Extrato / Fatura CSV ---
class ImportacaoExtratoCsvRequest(BaseModel):
    conteudo_csv: Optional[str] = Field(default=None, description="Conteúdo bruto do arquivo CSV")
    conteudo_pdf_base64: Optional[str] = Field(
        default=None,
        description="Conteúdo em Base64 do arquivo PDF da fatura do cartão de crédito",
    )
    nome_arquivo: Optional[str] = Field(default=None)
    modo_importacao: str = Field(
        default="AUTO",
        description="AUTO | CONTA_CORRENTE | FATURA_CARTAO | FATURA_PDF",
    )
    cartao_credito_id: Optional[int] = Field(
        default=None,
        description="Cartão de crédito para vincular compras no crédito",
    )
    regra_ultimo_dia_credito_proximo_mes: bool = Field(
        default=True,
        description="Se True, compras no crédito realizadas no último dia do mês entram na fatura/competência do mês seguinte",
    )
    ignorar_fatura_cartao_no_extrato: bool = Field(
        default=True,
        description="Se True, ignora linhas 'Pagamento Fatura' no extrato bancário para não duplicar com os gastos do cartão",
    )
    ignorar_duplicados: bool = Field(
        default=True,
        description="Se True, evita lançar transações idênticas (mesma data, valor e descrição) ou já cobertas por fixos no mês",
    )


class ItemImportadoResumo(BaseModel):
    linha: int
    data_original: date
    data_competencia_lancada: date
    historico: str
    descricao: str
    valor: Decimal
    tipo: TipoTransacao
    categoria_nome: str
    meio_pagamento: str
    deslocado_proximo_mes: bool = False
    status: str  # "IMPORTADO" | "IGNORADO_DUPLICADO" | "IGNORADO_PAGAMENTO_FATURA"
    motivo: Optional[str] = None


class ImportacaoExtratoCsvResponse(BaseModel):
    total_linhas_lidas: int
    total_importados: int
    total_ignorados: int
    total_deslocados_proximo_mes: int
    meses_afetados: list[str]
    itens: list[ItemImportadoResumo]

