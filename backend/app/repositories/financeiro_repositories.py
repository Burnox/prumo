from datetime import date
from decimal import Decimal
from typing import Optional, Sequence

from sqlalchemy import delete, extract, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cartao_credito import CartaoCredito, FaturaCartao
from app.models.emprestimo import Emprestimo
from app.models.recorrente import LancamentoRecorrente
from app.models.renda import Renda, TipoRenda
from app.models.transacao import Categoria, StatusFatura, TipoTransacao, Transacao
from app.repositories.base import BaseRepository
from app.schemas.cartao_credito import CartaoCreditoCreate, CartaoCreditoUpdate
from app.schemas.emprestimo import EmprestimoCreate, EmprestimoUpdate
from app.schemas.renda import RendaCreate, RendaUpdate
from app.schemas.transacao import (
    CategoriaCreate,
    LancamentoRecorrenteCreate,
    LancamentoRecorrenteUpdate,
    TransacaoCreate,
    TransacaoUpdate,
)


class CategoriaRepository(
    BaseRepository[Categoria, CategoriaCreate, CategoriaCreate]
):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Categoria, session)

    def _condicao_visibilidade(self):
        uid = self.usuario_id
        if uid is not None:
            return or_(Categoria.sistema.is_(True), Categoria.usuario_id == uid)
        return Categoria.sistema.is_(True)

    async def get_by_id(self, obj_id: int) -> Optional[Categoria]:
        stmt = select(Categoria).where(
            Categoria.id == obj_id, self._condicao_visibilidade()
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_all(self, skip: int = 0, limit: int = 100) -> Sequence[Categoria]:
        stmt = (
            select(Categoria)
            .where(self._condicao_visibilidade())
            .order_by(Categoria.sistema.desc(), Categoria.id.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_nome(self, nome: str) -> Optional[Categoria]:
        stmt = (
            select(Categoria)
            .where(Categoria.nome == nome, self._condicao_visibilidade())
            .order_by(Categoria.sistema.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def create(self, schema: CategoriaCreate) -> Categoria:
        db_obj = Categoria(
            **schema.model_dump(),
            usuario_id=self.usuario_id,
            sistema=False,
        )
        self.session.add(db_obj)
        await self.session.commit()
        await self.session.refresh(db_obj)
        return db_obj


class RendaRepository(BaseRepository[Renda, RendaCreate, RendaUpdate]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Renda, session)

    async def listar_todas_ordenadas(self) -> Sequence[Renda]:
        stmt = self._aplicar_filtro_usuario(select(Renda)).order_by(
            Renda.ativo.desc(), Renda.tipo.asc(), Renda.id.asc()
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def listar_fixas_ativas(self) -> Sequence[Renda]:
        stmt = self._aplicar_filtro_usuario(
            select(Renda).where(
                Renda.ativo.is_(True),
                Renda.tipo == TipoRenda.FIXA,
            )
        ).order_by(Renda.id.asc())
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def propagar_atualizacao_para_transacoes(
        self, renda: Renda, categoria_renda_id: int
    ) -> None:
        if not renda.ativo or renda.tipo != TipoRenda.FIXA:
            await self.session.execute(
                delete(Transacao).where(Transacao.origem_renda_id == renda.id)
            )
            await self.session.commit()
            return

        await self.session.execute(
            update(Transacao)
            .where(Transacao.origem_renda_id == renda.id)
            .values(
                descricao=renda.descricao,
                valor=renda.valor,
                tipo=TipoTransacao.RECEITA,
                categoria_id=categoria_renda_id,
            )
        )
        await self.session.commit()

    async def excluir_renda_e_transacoes(self, renda: Renda) -> None:
        await self.session.execute(
            delete(Transacao).where(Transacao.origem_renda_id == renda.id)
        )
        await self.session.delete(renda)
        await self.session.commit()


class LancamentoRecorrenteRepository(
    BaseRepository[
        LancamentoRecorrente, LancamentoRecorrenteCreate, LancamentoRecorrenteUpdate
    ]
):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(LancamentoRecorrente, session)

    async def listar_ativos(self) -> Sequence[LancamentoRecorrente]:
        stmt = self._aplicar_filtro_usuario(
            select(LancamentoRecorrente).where(LancamentoRecorrente.ativo.is_(True))
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def propagar_atualizacao_para_transacoes(
        self, recorrente: LancamentoRecorrente
    ) -> None:
        await self.session.execute(
            update(Transacao)
            .where(Transacao.origem_recorrente_id == recorrente.id)
            .values(
                descricao=recorrente.descricao,
                valor=recorrente.valor,
                tipo=recorrente.tipo,
                categoria_id=recorrente.categoria_id,
            )
        )
        await self.session.commit()

    async def excluir_recorrente_e_filhos(self, recorrente: LancamentoRecorrente) -> None:
        await self.session.execute(
            delete(Transacao).where(Transacao.origem_recorrente_id == recorrente.id)
        )
        await self.session.delete(recorrente)
        await self.session.commit()


class CartaoCreditoRepository(
    BaseRepository[CartaoCredito, CartaoCreditoCreate, CartaoCreditoUpdate]
):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(CartaoCredito, session)

    async def obter_ou_criar_fatura_aberta(
        self, cartao: CartaoCredito, mes: int, ano: int
    ) -> FaturaCartao:
        stmt = select(FaturaCartao).where(
            FaturaCartao.cartao_id == cartao.id,
            FaturaCartao.mes_referencia == mes,
            FaturaCartao.ano_referencia == ano,
        )
        if self.usuario_id is not None:
            stmt = stmt.where(FaturaCartao.usuario_id == self.usuario_id)
        result = await self.session.execute(stmt)
        fatura = result.scalar_one_or_none()
        if fatura is None:
            dia_venc = min(cartao.dia_vencimento, 28)
            fatura = FaturaCartao(
                usuario_id=cartao.usuario_id,
                cartao_id=cartao.id,
                mes_referencia=mes,
                ano_referencia=ano,
                data_vencimento=date(ano, mes, dia_venc),
                valor_acumulado=Decimal("0.00"),
                status=StatusFatura.ABERTA,
            )
            self.session.add(fatura)
            await self.session.flush()
        return fatura

    async def recalcular_fatura(self, fatura_id: int) -> None:
        stmt_fatura = select(FaturaCartao).where(FaturaCartao.id == fatura_id)
        if self.usuario_id is not None:
            stmt_fatura = stmt_fatura.where(FaturaCartao.usuario_id == self.usuario_id)
        res = await self.session.execute(stmt_fatura)
        fatura = res.scalar_one_or_none()
        if not fatura:
            return
        stmt_trans = select(Transacao).where(Transacao.fatura_id == fatura_id)
        res_trans = await self.session.execute(stmt_trans)
        lancamentos = res_trans.scalars().all()
        fatura.valor_acumulado = sum(
            (Decimal(t.valor) for t in lancamentos), Decimal("0.00")
        )
        self.session.add(fatura)
        await self.session.commit()

    async def excluir_cartao_e_filhos(self, cartao: CartaoCredito) -> None:
        await self.session.execute(
            delete(Transacao).where(Transacao.cartao_credito_id == cartao.id)
        )
        await self.session.execute(
            delete(LancamentoRecorrente).where(
                LancamentoRecorrente.cartao_credito_id == cartao.id
            )
        )
        await self.session.execute(
            delete(FaturaCartao).where(FaturaCartao.cartao_id == cartao.id)
        )
        await self.session.delete(cartao)
        await self.session.commit()


class EmprestimoRepository(
    BaseRepository[Emprestimo, EmprestimoCreate, EmprestimoUpdate]
):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Emprestimo, session)

    async def propagar_atualizacao_para_transacoes(self, emprestimo: Emprestimo) -> None:
        if emprestimo.descontado_em_folha or "consignado" in emprestimo.descricao.lower():
            await self.session.execute(
                delete(Transacao).where(Transacao.origem_emprestimo_id == emprestimo.id)
            )
            await self.session.commit()
            return

        await self.session.execute(
            update(Transacao)
            .where(Transacao.origem_emprestimo_id == emprestimo.id)
            .values(valor=emprestimo.valor_parcela)
        )
        await self.session.commit()

    async def excluir_emprestimo_e_parcelas(self, emprestimo: Emprestimo) -> None:
        await self.session.execute(
            delete(Transacao).where(Transacao.origem_emprestimo_id == emprestimo.id)
        )
        await self.session.delete(emprestimo)
        await self.session.commit()


class TransacaoRepository(
    BaseRepository[Transacao, TransacaoCreate, TransacaoUpdate]
):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Transacao, session)

    async def listar_filtradas(
        self,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        tipo: Optional[TipoTransacao] = None,
        categoria_id: Optional[int] = None,
    ) -> Sequence[Transacao]:
        stmt = self._aplicar_filtro_usuario(select(Transacao)).order_by(
            Transacao.data_competencia.desc(), Transacao.id.desc()
        )
        if mes is not None:
            stmt = stmt.where(extract("month", Transacao.data_competencia) == mes)
        if ano is not None:
            stmt = stmt.where(extract("year", Transacao.data_competencia) == ano)
        if tipo is not None:
            stmt = stmt.where(Transacao.tipo == tipo)
        if categoria_id is not None:
            stmt = stmt.where(Transacao.categoria_id == categoria_id)

        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def buscar_por_origem_no_mes(
        self,
        mes: int,
        ano: int,
        origem_recorrente_id: Optional[int] = None,
        origem_emprestimo_id: Optional[int] = None,
        origem_renda_id: Optional[int] = None,
    ) -> Optional[Transacao]:
        stmt = self._aplicar_filtro_usuario(select(Transacao)).where(
            extract("month", Transacao.data_competencia) == mes,
            extract("year", Transacao.data_competencia) == ano,
        )
        if origem_recorrente_id is not None:
            stmt = stmt.where(Transacao.origem_recorrente_id == origem_recorrente_id)
        if origem_emprestimo_id is not None:
            stmt = stmt.where(Transacao.origem_emprestimo_id == origem_emprestimo_id)
        if origem_renda_id is not None:
            stmt = stmt.where(Transacao.origem_renda_id == origem_renda_id)
        res = await self.session.execute(stmt)
        return res.scalars().first()

    async def excluir_grupo_parcelamento(self, grupo_parcelamento: str) -> set[int]:
        stmt = self._aplicar_filtro_usuario(select(Transacao)).where(
            Transacao.grupo_parcelamento == grupo_parcelamento
        )
        res = await self.session.execute(stmt)
        itens = res.scalars().all()
        faturas_afetadas = {t.fatura_id for t in itens if t.fatura_id is not None}
        stmt_del = delete(Transacao).where(
            Transacao.grupo_parcelamento == grupo_parcelamento
        )
        if self.usuario_id is not None:
            stmt_del = stmt_del.where(Transacao.usuario_id == self.usuario_id)
        await self.session.execute(stmt_del)
        await self.session.commit()
        return faturas_afetadas
