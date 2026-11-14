import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cartao_credito import CartaoCredito
from app.models.importacao import Importacao
from app.models.usuario import Assinatura, Plano


class PlanoService:
    """Gerencia a assinatura do usuário e aplica os limites do plano (FREE vs PRO)."""

    def __init__(self, session: AsyncSession, usuario_id: uuid.UUID):
        self.session = session
        self.usuario_id = usuario_id

    async def obter_plano_ativo(self) -> Plano:
        stmt = (
            select(Assinatura)
            .options(selectinload(Assinatura.plano))
            .where(
                Assinatura.usuario_id == self.usuario_id,
                Assinatura.status == "ATIVA",
            )
            .order_by(Assinatura.id.desc())
        )
        res = await self.session.execute(stmt)
        assinatura = res.scalars().first()
        if assinatura and assinatura.plano:
            return assinatura.plano

        # Fallback para plano FREE
        res_free = await self.session.execute(
            select(Plano).where(Plano.codigo == "FREE")
        )
        plano_free = res_free.scalar_one_or_none()
        if plano_free:
            return plano_free

        # Caso extremo em que a tabela planos ainda esteja vazia
        return Plano(
            id=1,
            codigo="FREE",
            nome="Gratuito",
            preco_mensal=0,
            limites={"max_cartoes": 1, "max_importacoes_mes": 5, "simulador_amortizacao": False},
        )

    async def verificar_limite_cartoes(self) -> None:
        plano = await self.obter_plano_ativo()
        max_cartoes = (plano.limites or {}).get("max_cartoes")
        if max_cartoes is None:
            return

        stmt = select(func.count(CartaoCredito.id)).where(
            CartaoCredito.usuario_id == self.usuario_id
        )
        total = (await self.session.execute(stmt)).scalar() or 0
        if total >= int(max_cartoes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Seu plano {plano.nome} permite até {max_cartoes} cartão(ões) de crédito. "
                    "Faça upgrade para o plano PRO na aba Minha Conta para cadastrar cartões ilimitados."
                ),
            )

    async def verificar_limite_importacoes_mes(self) -> None:
        plano = await self.obter_plano_ativo()
        max_imp = (plano.limites or {}).get("max_importacoes_mes")
        if max_imp is None:
            return

        agora = datetime.now(timezone.utc)
        inicio_mes = datetime(agora.year, agora.month, 1, tzinfo=timezone.utc)
        stmt = select(func.count(Importacao.id)).where(
            Importacao.usuario_id == self.usuario_id,
            Importacao.criado_em >= inicio_mes,
        )
        total = (await self.session.execute(stmt)).scalar() or 0
        if total >= int(max_imp):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Limite de {max_imp} importações mensais do plano {plano.nome} atingido. "
                    "Faça upgrade para o plano PRO para importações ilimitadas."
                ),
            )

    async def registrar_importacao(self, tipo: str, nome_arquivo: Optional[str] = None) -> None:
        imp = Importacao(
            usuario_id=self.usuario_id,
            tipo=tipo[:20],
            nome_arquivo=(nome_arquivo or "")[:255] or None,
        )
        self.session.add(imp)
        await self.session.flush()

    async def verificar_simulador_amortizacao(self) -> None:
        plano = await self.obter_plano_ativo()
        permitido = (plano.limites or {}).get("simulador_amortizacao", False)
        if not permitido:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"O Simulador de Amortização Price é exclusivo do plano PRO (plano atual: {plano.nome}). "
                    "Ative o plano PRO gratuitamente em Minha Conta para liberar este recurso."
                ),
            )
