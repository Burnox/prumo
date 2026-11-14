from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class GastoCategoriaItem(BaseModel):
    categoria_id: int
    categoria_nome: str
    icone: str
    total: Decimal
    percentual_despesas: Decimal
    percentual_receitas: Decimal
    quantidade_lancamentos: int
    cor: str = "#6366f1"


class FaturaMesAnteriorItem(BaseModel):
    cartao_id: int
    cartao_nome: str
    mes_referencia: int
    ano_referencia: int
    dia_fechamento: int
    dia_vencimento: int
    data_vencimento_no_mes: str
    valor_fatura: Decimal
    quantidade_lancamentos: int


class SugestaoCorteItem(BaseModel):
    titulo: str
    descricao: str
    categoria_alvo: str
    severidade: Literal["ALTA", "MEDIA", "BAIXA", "POSITIVA"]
    gasto_atual: Decimal
    meta_sugerida: Decimal
    economia_mensal_estimada: Decimal
    economia_anual_estimada: Decimal


class Regra503020Resumo(BaseModel):
    gastos_fixos_valor: Decimal
    gastos_fixos_pct: Decimal
    gastos_fixos_meta_pct: Decimal = Decimal("50.00")
    gastos_variaveis_valor: Decimal
    gastos_variaveis_pct: Decimal
    gastos_variaveis_meta_pct: Decimal = Decimal("30.00")
    reserva_poupanca_valor: Decimal
    reserva_poupanca_pct: Decimal
    reserva_poupanca_meta_pct: Decimal = Decimal("20.00")


class RelatorioMensalResponse(BaseModel):
    mes: int
    ano: int
    mes_anterior: int
    ano_anterior: int
    proximo_mes: int
    proximo_ano: int

    # Receitas e Gastos no Débito / PIX do mês selecionado
    total_receitas: Decimal
    despesas_fixas: Decimal
    despesas_variaveis_vista: Decimal
    despesas_debito_pix_total: Decimal

    # Fatura do mês anterior (paga no mês selecionado - Visão Gasto Mensal / Caixa)
    fatura_cartao_mes_anterior: Decimal
    faturas_mes_anterior_detalhe: list[FaturaMesAnteriorItem] = Field(default_factory=list)
    total_gasto_mensal_caixa: Decimal = Field(
        ...,
        description="Soma dos gastos no Débito/PIX do mês atual + Fatura do cartão do mês anterior paga neste mês",
    )
    saldo_mensal_caixa: Decimal = Field(
        ...,
        description="Receitas do mês menos Total de Gasto Mensal (Débito/PIX + Fatura do mês anterior)",
    )
    taxa_poupanca_caixa_pct: Decimal

    # Compras no Cartão de Crédito realizadas no mês selecionado (Visão Crédito - paga no mês seguinte)
    despesas_cartao_credito: Decimal
    despesas_cartao_fixas: Decimal = Decimal("0.00")
    despesas_cartao_variaveis_vista: Decimal = Decimal("0.00")
    despesas_cartao_parceladas: Decimal = Decimal("0.00")
    quantidade_compras_credito: int = 0
    comprometimento_renda_cartao_pct: Decimal = Decimal("0.00")
    limite_total_cartoes: Decimal = Decimal("0.00")

    # Campos gerais / compatibilidade
    total_despesas: Decimal
    saldo_bancario_disponivel: Decimal = Field(
        ..., description="Receitas menos despesas que abatem o saldo bancário no Débito/PIX"
    )
    resultado_liquido_mensal: Decimal = Field(
        ..., description="Saldo líquido mensal de caixa (Receitas - Débito/PIX - Fatura Mês Anterior)"
    )
    taxa_poupanca_pct: Decimal
    regra_50_30_20: Regra503020Resumo

    # Gráficos de categorias para cada visão
    gastos_por_categoria: list[GastoCategoriaItem] = Field(
        default_factory=list,
        description="Categorias do Gasto Mensal (Débito/PIX do mês + Fatura do mês anterior consolidada)",
    )
    gastos_por_categoria_caixa_expandido: list[GastoCategoriaItem] = Field(
        default_factory=list,
        description="Categorias do Gasto Mensal expandindo as categorias internas da fatura do mês anterior",
    )
    gastos_por_categoria_credito: list[GastoCategoriaItem] = Field(
        default_factory=list,
        description="Categorias exclusivas das compras no cartão de crédito realizadas no mês selecionado",
    )

    sugestoes_corte: list[SugestaoCorteItem]
    potencial_economia_mensal: Decimal
    potencial_economia_anual: Decimal
