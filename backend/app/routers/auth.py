from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.ratelimit import limiter_login, limiter_registro, limiter_reset
from app.core.security import (
    criar_access_token,
    gerar_hash_senha,
    gerar_token_opaco,
    hash_token_opaco,
    precisa_rehash,
    verificar_senha,
)
from app.models.usuario import Assinatura, Perfil, Plano, RefreshToken, TokenConta, Usuario
from app.schemas.usuario import (
    EsqueciSenhaRequest,
    LoginRequest,
    MensagemResponse,
    PlanoRead,
    ReenviarVerificacaoRequest,
    RegistroRequest,
    ResetarSenhaRequest,
    TokenResponse,
    UsuarioRead,
    VerificarEmailRequest,
)
from app.services.email_service import enviar_email_reset_senha, enviar_email_verificacao
from app.services.plano_service import PlanoService

router = APIRouter(prefix="/auth", tags=["Autenticação"])

COOKIE_REFRESH_NAME = "prumo_refresh_token"


async def _montar_usuario_read(session: AsyncSession, usuario: Usuario) -> UsuarioRead:
    stmt = (
        select(Usuario)
        .options(
            selectinload(Usuario.perfil),
            selectinload(Usuario.assinaturas).selectinload(Assinatura.plano),
        )
        .where(Usuario.id == usuario.id)
    )
    res = await session.execute(stmt)
    user_full = res.scalar_one()
    plano_service = PlanoService(session, user_full.id)
    plano_ativo = await plano_service.obter_plano_ativo()

    dto = UsuarioRead.model_validate(user_full)
    dto.plano_atual = PlanoRead.model_validate(plano_ativo)
    return dto


async def _emitir_sessao(
    session: AsyncSession,
    usuario: Usuario,
    request: Request,
    response: Response,
) -> TokenResponse:
    access_token = criar_access_token(usuario.id)
    raw_refresh, refresh_hash = gerar_token_opaco()
    expira_em = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_dias)

    rt = RefreshToken(
        usuario_id=usuario.id,
        token_hash=refresh_hash,
        expira_em=expira_em,
        user_agent=(request.headers.get("user-agent") or "")[:255] or None,
    )
    session.add(rt)
    await session.commit()

    response.set_cookie(
        key=COOKIE_REFRESH_NAME,
        value=raw_refresh,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_dias * 86400,
        path="/api/v1/auth",
    )

    user_dto = await _montar_usuario_read(session, usuario)
    return TokenResponse(access_token=access_token, usuario=user_dto)


@router.post(
    "/registro",
    response_model=MensagemResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limiter_registro)],
)
async def registrar_usuario(
    payload: RegistroRequest,
    session: AsyncSession = Depends(get_db),
) -> MensagemResponse:
    email_norm = payload.email.strip().lower()
    existente = (
        await session.execute(select(Usuario).where(Usuario.email == email_norm))
    ).scalar_one_or_none()
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta cadastrada com este endereço de e-mail.",
        )

    exige_verificacao = settings.require_email_verification
    novo_usuario = Usuario(
        email=email_norm,
        nome=payload.nome.strip(),
        senha_hash=gerar_hash_senha(payload.senha),
        ativo=True,
        email_verificado=not exige_verificacao,
    )
    session.add(novo_usuario)
    await session.flush()

    perfil = Perfil(
        usuario_id=novo_usuario.id,
        nome_exibicao=payload.nome.strip().split()[0],
        moeda="BRL",
        fuso="America/Sao_Paulo",
        onboarding_concluido=False,
    )
    session.add(perfil)

    # Vincula ao plano FREE inicial
    plano_free = (
        await session.execute(select(Plano).where(Plano.codigo == "FREE"))
    ).scalar_one_or_none()
    if plano_free:
        session.add(
            Assinatura(
                usuario_id=novo_usuario.id,
                plano_id=plano_free.id,
                status="ATIVA",
            )
        )

    if not exige_verificacao:
        await session.commit()
        return MensagemResponse(
            mensagem="Conta criada com sucesso! Você já pode entrar com seu e-mail e senha.",
        )

    raw_token, token_hash = gerar_token_opaco()
    expira_em = datetime.now(timezone.utc) + timedelta(hours=settings.email_token_horas)
    session.add(
        TokenConta(
            usuario_id=novo_usuario.id,
            tipo="VERIFICAR_EMAIL",
            token_hash=token_hash,
            expira_em=expira_em,
        )
    )
    await session.commit()

    await enviar_email_verificacao(
        email=novo_usuario.email,
        nome=novo_usuario.nome,
        token=raw_token,
    )

    return MensagemResponse(
        mensagem=(
            "Conta criada com sucesso! Enviamos um link e código de confirmação para seu e-mail "
            "(em desenvolvimento local, confira em http://localhost:8025)."
        ),
        token_dev=raw_token if settings.environment == "development" else None,
    )


@router.post("/verificar-email", response_model=TokenResponse)
async def verificar_email(
    payload: VerificarEmailRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    thash = hash_token_opaco(payload.token.strip())
    agora = datetime.now(timezone.utc)

    stmt = select(TokenConta).where(
        TokenConta.token_hash == thash,
        TokenConta.tipo == "VERIFICAR_EMAIL",
        TokenConta.usado_em.is_(None),
    )
    tk = (await session.execute(stmt)).scalar_one_or_none()
    if not tk or tk.expira_em < agora:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Código de verificação inválido ou expirado.",
        )

    usuario = (
        await session.execute(select(Usuario).where(Usuario.id == tk.usuario_id))
    ).scalar_one_or_none()
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuário não encontrado.",
        )

    tk.usado_em = agora
    usuario.email_verificado = True
    session.add(tk)
    session.add(usuario)
    await session.commit()

    return await _emitir_sessao(session, usuario, request, response)


@router.post(
    "/reenviar-verificacao",
    response_model=MensagemResponse,
    dependencies=[Depends(limiter_reset)],
)
async def reenviar_verificacao(
    payload: ReenviarVerificacaoRequest,
    session: AsyncSession = Depends(get_db),
) -> MensagemResponse:
    email_norm = payload.email.strip().lower()
    usuario = (
        await session.execute(select(Usuario).where(Usuario.email == email_norm))
    ).scalar_one_or_none()

    if not usuario or usuario.email_verificado:
        return MensagemResponse(
            mensagem="Se a conta existir e estiver pendente, um novo código foi enviado."
        )

    raw_token, token_hash = gerar_token_opaco()
    expira_em = datetime.now(timezone.utc) + timedelta(hours=settings.email_token_horas)
    session.add(
        TokenConta(
            usuario_id=usuario.id,
            tipo="VERIFICAR_EMAIL",
            token_hash=token_hash,
            expira_em=expira_em,
        )
    )
    await session.commit()

    await enviar_email_verificacao(usuario.email, usuario.nome, raw_token)
    return MensagemResponse(
        mensagem="Novo código de confirmação enviado para seu e-mail.",
        token_dev=raw_token if settings.environment == "development" else None,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(limiter_login)],
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    email_norm = payload.email.strip().lower()
    usuario = (
        await session.execute(select(Usuario).where(Usuario.email == email_norm))
    ).scalar_one_or_none()

    if not usuario or not usuario.senha_hash or not verificar_senha(payload.senha, usuario.senha_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha incorretos.",
        )

    if not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta conta está desativada.",
        )

    if not usuario.email_verificado:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="EMAIL_NAO_VERIFICADO: Confirme seu e-mail para entrar.",
        )

    if precisa_rehash(usuario.senha_hash):
        usuario.senha_hash = gerar_hash_senha(payload.senha)
        session.add(usuario)
        await session.commit()

    return await _emitir_sessao(session, usuario, request, response)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_session(
    request: Request,
    response: Response,
    prumo_refresh_token: Optional[str] = Cookie(default=None),
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    if not prumo_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token ausente.",
        )

    thash = hash_token_opaco(prumo_refresh_token)
    agora = datetime.now(timezone.utc)
    stmt = select(RefreshToken).where(RefreshToken.token_hash == thash)
    rt = (await session.execute(stmt)).scalar_one_or_none()

    if not rt or rt.revogado_em is not None or rt.expira_em < agora:
        response.delete_cookie(COOKIE_REFRESH_NAME, path="/api/v1/auth")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão expirada. Faça login novamente.",
        )

    # Rotaciona o refresh token
    rt.revogado_em = agora
    session.add(rt)

    usuario = (
        await session.execute(select(Usuario).where(Usuario.id == rt.usuario_id))
    ).scalar_one_or_none()
    if not usuario or not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inválido.",
        )

    return await _emitir_sessao(session, usuario, request, response)


@router.post("/logout", response_model=MensagemResponse)
async def logout(
    response: Response,
    prumo_refresh_token: Optional[str] = Cookie(default=None),
    session: AsyncSession = Depends(get_db),
) -> MensagemResponse:
    if prumo_refresh_token:
        thash = hash_token_opaco(prumo_refresh_token)
        agora = datetime.now(timezone.utc)
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == thash, RefreshToken.revogado_em.is_(None))
            .values(revogado_em=agora)
        )
        await session.commit()

    response.delete_cookie(COOKIE_REFRESH_NAME, path="/api/v1/auth")
    return MensagemResponse(mensagem="Sessão encerrada com sucesso.")


@router.post(
    "/esqueci-senha",
    response_model=MensagemResponse,
    dependencies=[Depends(limiter_reset)],
)
async def esqueci_senha(
    payload: EsqueciSenhaRequest,
    session: AsyncSession = Depends(get_db),
) -> MensagemResponse:
    email_norm = payload.email.strip().lower()
    usuario = (
        await session.execute(select(Usuario).where(Usuario.email == email_norm))
    ).scalar_one_or_none()

    raw_token_dev = None
    if usuario and usuario.ativo:
        raw_token, token_hash = gerar_token_opaco()
        expira_em = datetime.now(timezone.utc) + timedelta(
            minutes=settings.reset_token_minutos
        )
        session.add(
            TokenConta(
                usuario_id=usuario.id,
                tipo="RESET_SENHA",
                token_hash=token_hash,
                expira_em=expira_em,
            )
        )
        await session.commit()
        await enviar_email_reset_senha(usuario.email, usuario.nome, raw_token)
        if settings.environment == "development":
            raw_token_dev = raw_token

    return MensagemResponse(
        mensagem="Se o e-mail estiver cadastrado, enviamos as instruções de redefinição de senha.",
        token_dev=raw_token_dev,
    )


@router.post("/resetar-senha", response_model=MensagemResponse)
async def resetar_senha(
    payload: ResetarSenhaRequest,
    session: AsyncSession = Depends(get_db),
) -> MensagemResponse:
    thash = hash_token_opaco(payload.token.strip())
    agora = datetime.now(timezone.utc)

    stmt = select(TokenConta).where(
        TokenConta.token_hash == thash,
        TokenConta.tipo == "RESET_SENHA",
        TokenConta.usado_em.is_(None),
    )
    tk = (await session.execute(stmt)).scalar_one_or_none()
    if not tk or tk.expira_em < agora:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Código de redefinição inválido ou expirado.",
        )

    usuario = (
        await session.execute(select(Usuario).where(Usuario.id == tk.usuario_id))
    ).scalar_one_or_none()
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuário não encontrado.",
        )

    tk.usado_em = agora
    usuario.senha_hash = gerar_hash_senha(payload.nova_senha)
    usuario.email_verificado = True
    session.add(tk)
    session.add(usuario)

    # Revoga todos os refresh tokens anteriores por segurança
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.usuario_id == usuario.id, RefreshToken.revogado_em.is_(None))
        .values(revogado_em=agora)
    )
    await session.commit()

    return MensagemResponse(mensagem="Senha redefinida com sucesso! Você já pode fazer login.")
