from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser
from app.core.security import gerar_hash_senha, verificar_senha
from app.facades.emprestimo_facade import EmprestimoFacade
from app.facades.financeiro_facade import FinanceiroFacade
from app.models.usuario import Assinatura, Perfil, Plano, RefreshToken
from app.routers.auth import COOKIE_REFRESH_NAME, _montar_usuario_read
from app.schemas.usuario import (
    AlterarSenhaRequest,
    ExcluirContaRequest,
    MensagemResponse,
    PerfilUpdate,
    PlanoRead,
    TrocarPlanoRequest,
    UsuarioRead,
)

router = APIRouter(prefix="/usuarios", tags=["Minha Conta & Planos"])


@router.get("/me", response_model=UsuarioRead)
async def obter_minha_conta(
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> UsuarioRead:
    return await _montar_usuario_read(session, current_user)


@router.patch("/me/perfil", response_model=UsuarioRead)
async def atualizar_meu_perfil(
    payload: PerfilUpdate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> UsuarioRead:
    dados = payload.model_dump(exclude_unset=True)
    if "nome" in dados and dados["nome"]:
        current_user.nome = dados.pop("nome").strip()
        session.add(current_user)

    perfil = current_user.perfil
    if not perfil:
        perfil = Perfil(usuario_id=current_user.id)
        session.add(perfil)

    for campo, valor in dados.items():
        setattr(perfil, campo, valor)

    session.add(perfil)
    await session.commit()
    return await _montar_usuario_read(session, current_user)


@router.post("/me/alterar-senha", response_model=MensagemResponse)
async def alterar_minha_senha(
    payload: AlterarSenhaRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> MensagemResponse:
    if not current_user.senha_hash or not verificar_senha(
        payload.senha_atual, current_user.senha_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A senha atual informada está incorreta.",
        )

    current_user.senha_hash = gerar_hash_senha(payload.nova_senha)
    session.add(current_user)

    agora = datetime.now(timezone.utc)
    await session.execute(
        update(RefreshToken)
        .where(
            RefreshToken.usuario_id == current_user.id,
            RefreshToken.revogado_em.is_(None),
        )
        .values(revogado_em=agora)
    )
    await session.commit()
    return MensagemResponse(mensagem="Senha atualizada com sucesso.")


@router.get("/planos", response_model=list[PlanoRead])
async def listar_planos(
    session: AsyncSession = Depends(get_db),
) -> list[PlanoRead]:
    res = await session.execute(select(Plano).order_by(Plano.id.asc()))
    return [PlanoRead.model_validate(p) for p in res.scalars().all()]


@router.post("/me/plano", response_model=UsuarioRead)
async def alterar_meu_plano(
    payload: TrocarPlanoRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> UsuarioRead:
    codigo = payload.codigo_plano.strip().upper()
    plano = (
        await session.execute(select(Plano).where(Plano.codigo == codigo))
    ).scalar_one_or_none()
    if not plano:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plano informado não encontrado (use FREE ou PRO).",
        )

    agora = datetime.now(timezone.utc)
    await session.execute(
        update(Assinatura)
        .where(
            Assinatura.usuario_id == current_user.id,
            Assinatura.status == "ATIVA",
        )
        .values(status="CANCELADA", fim=agora)
    )

    nova = Assinatura(
        usuario_id=current_user.id,
        plano_id=plano.id,
        status="ATIVA",
    )
    session.add(nova)
    await session.commit()
    return await _montar_usuario_read(session, current_user)


@router.get("/me/exportar-dados")
async def exportar_meus_dados_lgpd(
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    fin_facade = FinanceiroFacade(session)
    emp_facade = EmprestimoFacade(session)

    usuario_dto = await _montar_usuario_read(session, current_user)
    rendas_dto = await fin_facade.obter_resumo_rendas()
    cartoes_dto = await fin_facade.listar_cartoes()
    recorrentes_dto = await fin_facade.listar_recorrentes()
    emprestimos_dto = await emp_facade.listar_emprestimos()
    transacoes_dto = await fin_facade.listar_transacoes()

    return {
        "exportado_em": datetime.now(timezone.utc).isoformat(),
        "conta": usuario_dto.model_dump(mode="json"),
        "rendas": rendas_dto.model_dump(mode="json"),
        "cartoes_credito": [c.model_dump(mode="json") for c in cartoes_dto],
        "gastos_fixos_recorrentes": [r.model_dump(mode="json") for r in recorrentes_dto],
        "emprestimos": [e.model_dump(mode="json") for e in emprestimos_dto],
        "transacoes": [t.model_dump(mode="json") for t in transacoes_dto],
    }


@router.post("/me/excluir-conta", status_code=status.HTTP_204_NO_CONTENT)
async def excluir_minha_conta_lgpd(
    payload: ExcluirContaRequest,
    response: Response,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> Response:
    if not current_user.senha_hash or not verificar_senha(
        payload.senha, current_user.senha_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Senha incorreta. Não foi possível confirmar a exclusão da conta.",
        )

    await session.delete(current_user)
    await session.commit()
    response.delete_cookie(COOKIE_REFRESH_NAME, path="/api/v1/auth")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
