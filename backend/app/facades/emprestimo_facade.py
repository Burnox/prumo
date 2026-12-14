from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.financeiro_repositories import EmprestimoRepository
from app.schemas.emprestimo import (
    EfetivarAmortizacaoRequest,
    EmprestimoCreate,
    EmprestimoRead,
    EmprestimoUpdate,
    SimulacaoAmortizacaoRequest,
    SimulacaoAmortizacaoResponse,
)
from app.services.emprestimo_service import EmprestimoService


class EmprestimoFacade:
    """
    Camada Facade (Orquestração):
    Recebe chamadas dos Routers, coordena Services e Repositories e devolve
    os Schemas Pydantic prontos para serialização HTTP.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.repository = EmprestimoRepository(session)
        self.service = EmprestimoService(self.repository)

    async def listar_emprestimos(self) -> list[EmprestimoRead]:
        itens = await self.repository.list_all(limit=100)
        return [EmprestimoRead.model_validate(i) for i in itens]

    async def criar_emprestimo(self, payload: EmprestimoCreate) -> EmprestimoRead:
        emprestimo = await self.service.criar_emprestimo_inteligente(payload)
        return EmprestimoRead.model_validate(emprestimo)

    async def atualizar_parcial(
        self, emprestimo_id: int, payload: EmprestimoUpdate
    ) -> EmprestimoRead:
        atualizado = await self.service.atualizar_emprestimo_inteligente(
            emprestimo_id, payload
        )
        await self.repository.propagar_atualizacao_para_transacoes(atualizado)
        return EmprestimoRead.model_validate(atualizado)

    async def pagar_proxima_parcela(self, emprestimo_id: int) -> EmprestimoRead:
        atualizado = await self.service.registrar_pagamento_parcela(emprestimo_id)
        return EmprestimoRead.model_validate(atualizado)

    async def deletar_emprestimo(self, emprestimo_id: int) -> None:
        db_obj = await self.repository.get_by_id(emprestimo_id)
        if not db_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Empréstimo não encontrado.",
            )
        await self.repository.excluir_emprestimo_e_parcelas(db_obj)

    async def simular_amortizacao(
        self, emprestimo_id: int, payload: SimulacaoAmortizacaoRequest
    ) -> SimulacaoAmortizacaoResponse:
        return await self.service.simular_amortizacao(
            emprestimo_id=emprestimo_id, payload=payload
        )

    async def efetivar_amortizacao(
        self, emprestimo_id: int, payload: EfetivarAmortizacaoRequest
    ) -> EmprestimoRead:
        atualizado = await self.service.efetivar_amortizacao(
            emprestimo_id=emprestimo_id, payload=payload
        )
        await self.repository.propagar_atualizacao_para_transacoes(atualizado)
        return EmprestimoRead.model_validate(atualizado)
