from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser, get_current_user
from app.facades.financeiro_facade import FinanceiroFacade
from app.models.transacao import TipoTransacao
from app.schemas.cartao_credito import (
    CartaoCreditoCreate,
    CartaoCreditoRead,
    CartaoCreditoUpdate,
)
from app.schemas.relatorio import RelatorioMensalResponse
from app.schemas.renda import (
    RendaCreate,
    RendaRead,
    RendaResumoResponse,
    RendaUpdate,
)
from app.schemas.transacao import (
    CategoriaCreate,
    CategoriaRead,
    ImportacaoExtratoCsvRequest,
    ImportacaoExtratoCsvResponse,
    LancamentoRecorrenteCreate,
    LancamentoRecorrenteRead,
    LancamentoRecorrenteUpdate,
    TransacaoCreate,
    TransacaoRead,
    TransacaoUpdate,
)

router = APIRouter(
    tags=["Gestão Financeira"],
    dependencies=[Depends(get_current_user)],
)


def get_financeiro_facade(
    _current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> FinanceiroFacade:
    return FinanceiroFacade(session)


# --- Rendas do Usuário (Fixas e Variáveis) ---
@router.get("/rendas", response_model=RendaResumoResponse)
async def obter_resumo_rendas(
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> RendaResumoResponse:
    return await facade.obter_resumo_rendas()


@router.post(
    "/rendas",
    response_model=RendaRead,
    status_code=status.HTTP_201_CREATED,
)
async def criar_renda(
    payload: RendaCreate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> RendaRead:
    return await facade.criar_renda(payload)


@router.patch(
    "/rendas/{renda_id}",
    response_model=RendaRead,
)
async def atualizar_renda(
    renda_id: int,
    payload: RendaUpdate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> RendaRead:
    return await facade.atualizar_renda(renda_id, payload)


@router.delete(
    "/rendas/{renda_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deletar_renda(
    renda_id: int,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> Response:
    await facade.deletar_renda(renda_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Categorias ---
@router.get("/categorias", response_model=list[CategoriaRead])
async def listar_categorias(
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> list[CategoriaRead]:
    return await facade.listar_categorias()


@router.post(
    "/categorias",
    response_model=CategoriaRead,
    status_code=status.HTTP_201_CREATED,
)
async def criar_categoria(
    payload: CategoriaCreate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> CategoriaRead:
    return await facade.criar_categoria(payload)


# --- Constantes / Gastos Fixos Recorrentes ---
@router.get("/recorrentes", response_model=list[LancamentoRecorrenteRead])
async def listar_recorrentes(
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> list[LancamentoRecorrenteRead]:
    return await facade.listar_recorrentes()


@router.post(
    "/recorrentes",
    response_model=LancamentoRecorrenteRead,
    status_code=status.HTTP_201_CREATED,
)
async def criar_recorrente(
    payload: LancamentoRecorrenteCreate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> LancamentoRecorrenteRead:
    return await facade.criar_recorrente(payload)


@router.patch(
    "/recorrentes/{recorrente_id}",
    response_model=LancamentoRecorrenteRead,
)
async def atualizar_recorrente(
    recorrente_id: int,
    payload: LancamentoRecorrenteUpdate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> LancamentoRecorrenteRead:
    return await facade.atualizar_recorrente(recorrente_id, payload)


@router.delete(
    "/recorrentes/{recorrente_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deletar_recorrente(
    recorrente_id: int,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> Response:
    await facade.deletar_recorrente(recorrente_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Cartões de Crédito ---
@router.get("/cartoes", response_model=list[CartaoCreditoRead])
async def listar_cartoes(
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> list[CartaoCreditoRead]:
    return await facade.listar_cartoes()


@router.post(
    "/cartoes",
    response_model=CartaoCreditoRead,
    status_code=status.HTTP_201_CREATED,
)
async def criar_cartao(
    payload: CartaoCreditoCreate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> CartaoCreditoRead:
    return await facade.criar_cartao(payload)


@router.patch(
    "/cartoes/{cartao_id}",
    response_model=CartaoCreditoRead,
)
async def atualizar_cartao(
    cartao_id: int,
    payload: CartaoCreditoUpdate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> CartaoCreditoRead:
    return await facade.atualizar_cartao(cartao_id, payload)


@router.delete(
    "/cartoes/{cartao_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deletar_cartao(
    cartao_id: int,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> Response:
    await facade.deletar_cartao(cartao_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Transações ---
@router.get("/transacoes", response_model=list[TransacaoRead])
async def listar_transacoes(
    mes: Optional[int] = Query(default=None, ge=1, le=12),
    ano: Optional[int] = Query(default=None, ge=2000, le=2100),
    tipo: Optional[TipoTransacao] = Query(default=None),
    categoria_id: Optional[int] = Query(default=None),
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> list[TransacaoRead]:
    return await facade.listar_transacoes(
        mes=mes, ano=ano, tipo=tipo, categoria_id=categoria_id
    )


@router.post(
    "/transacoes",
    response_model=TransacaoRead,
    status_code=status.HTTP_201_CREATED,
)
async def criar_transacao(
    payload: TransacaoCreate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> TransacaoRead:
    return await facade.criar_transacao(payload)


@router.patch("/transacoes/{transacao_id}", response_model=TransacaoRead)
async def atualizar_transacao(
    transacao_id: int,
    payload: TransacaoUpdate,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> TransacaoRead:
    return await facade.atualizar_transacao(transacao_id, payload)


@router.delete(
    "/transacoes/{transacao_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deletar_transacao(
    transacao_id: int,
    excluir_todas_parcelas: bool = Query(default=False),
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> Response:
    await facade.deletar_transacao(
        transacao_id=transacao_id,
        excluir_todas_parcelas=excluir_todas_parcelas,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/transacoes/importar-csv",
    response_model=ImportacaoExtratoCsvResponse,
    status_code=status.HTTP_201_CREATED,
)
async def importar_extrato_csv(
    payload: ImportacaoExtratoCsvRequest,
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> ImportacaoExtratoCsvResponse:
    return await facade.importar_extrato_csv(payload)


# --- Relatórios, Gráficos e Sugestões de Corte ---
@router.get("/relatorios/mensal", response_model=RelatorioMensalResponse)
async def obter_relatorio_mensal(
    mes: int = Query(default_factory=lambda: date.today().month, ge=1, le=12),
    ano: int = Query(default_factory=lambda: date.today().year, ge=2000, le=2100),
    facade: FinanceiroFacade = Depends(get_financeiro_facade),
) -> RelatorioMensalResponse:
    return await facade.obter_relatorio_mensal(mes=mes, ano=ano)
