from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser, get_current_user
from app.facades.emprestimo_facade import EmprestimoFacade
from app.schemas.emprestimo import (
    EfetivarAmortizacaoRequest,
    EmprestimoCreate,
    EmprestimoRead,
    EmprestimoUpdate,
    SimulacaoAmortizacaoRequest,
    SimulacaoAmortizacaoResponse,
)
from app.services.plano_service import PlanoService

router = APIRouter(
    prefix="/emprestimos",
    tags=["Empréstimos"],
    dependencies=[Depends(get_current_user)],
)


def get_emprestimo_facade(
    _current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> EmprestimoFacade:
    return EmprestimoFacade(session)


@router.get("/", response_model=list[EmprestimoRead])
async def listar_emprestimos(
    facade: EmprestimoFacade = Depends(get_emprestimo_facade),
) -> list[EmprestimoRead]:
    return await facade.listar_emprestimos()


@router.post(
    "/",
    response_model=EmprestimoRead,
    status_code=status.HTTP_201_CREATED,
)
async def criar_emprestimo(
    payload: EmprestimoCreate,
    facade: EmprestimoFacade = Depends(get_emprestimo_facade),
) -> EmprestimoRead:
    return await facade.criar_emprestimo(payload)


@router.patch(
    "/{emprestimo_id}",
    response_model=EmprestimoRead,
)
async def atualizar_emprestimo(
    emprestimo_id: int,
    payload: EmprestimoUpdate,
    facade: EmprestimoFacade = Depends(get_emprestimo_facade),
) -> EmprestimoRead:
    return await facade.atualizar_parcial(emprestimo_id, payload)


@router.post(
    "/{emprestimo_id}/pagar-parcela",
    response_model=EmprestimoRead,
)
async def pagar_proxima_parcela(
    emprestimo_id: int,
    facade: EmprestimoFacade = Depends(get_emprestimo_facade),
) -> EmprestimoRead:
    return await facade.pagar_proxima_parcela(emprestimo_id)


@router.delete(
    "/{emprestimo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deletar_emprestimo(
    emprestimo_id: int,
    facade: EmprestimoFacade = Depends(get_emprestimo_facade),
) -> Response:
    await facade.deletar_emprestimo(emprestimo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{emprestimo_id}/simular-amortizacao",
    response_model=SimulacaoAmortizacaoResponse,
    status_code=status.HTTP_200_OK,
)
async def simular_amortizacao(
    emprestimo_id: int,
    payload: SimulacaoAmortizacaoRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
    facade: EmprestimoFacade = Depends(get_emprestimo_facade),
) -> SimulacaoAmortizacaoResponse:
    plano_svc = PlanoService(session, current_user.id)
    await plano_svc.verificar_simulador_amortizacao()
    return await facade.simular_amortizacao(
        emprestimo_id=emprestimo_id,
        payload=payload,
    )


@router.post(
    "/{emprestimo_id}/amortizar",
    response_model=EmprestimoRead,
    status_code=status.HTTP_200_OK,
)
async def efetivar_amortizacao(
    emprestimo_id: int,
    payload: EfetivarAmortizacaoRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
    facade: EmprestimoFacade = Depends(get_emprestimo_facade),
) -> EmprestimoRead:
    plano_svc = PlanoService(session, current_user.id)
    await plano_svc.verificar_simulador_amortizacao()
    return await facade.efetivar_amortizacao(
        emprestimo_id=emprestimo_id,
        payload=payload,
    )
