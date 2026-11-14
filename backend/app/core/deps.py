from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import decodificar_access_token
from app.models.usuario import Assinatura, Usuario

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> Usuario:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária. Faça login para continuar.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = decodificar_access_token(credentials.credentials)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão expirada ou token inválido. Faça login novamente.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    stmt = (
        select(Usuario)
        .options(
            selectinload(Usuario.perfil),
            selectinload(Usuario.assinaturas).selectinload(Assinatura.plano),
        )
        .where(Usuario.id == user_id)
    )
    result = await session.execute(stmt)
    usuario = result.scalar_one_or_none()

    if not usuario or not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Conta não encontrada ou desativada.",
        )

    if not usuario.email_verificado:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Confirme seu e-mail antes de acessar a aplicação.",
        )

    # Configura o escopo multi-tenant na sessão SQLAlchemy e no PostgreSQL (RLS)
    session.info["usuario_id"] = usuario.id
    await session.execute(
        text("SELECT set_config('app.usuario_id', :uid, true)"),
        {"uid": str(usuario.id)},
    )
    return usuario


CurrentUser = Annotated[Usuario, Depends(get_current_user)]
