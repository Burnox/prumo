from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transacao import TipoTransacao
from app.repositories.financeiro_repositories import (
    CartaoCreditoRepository,
    CategoriaRepository,
    EmprestimoRepository,
    LancamentoRecorrenteRepository,
    RendaRepository,
    TransacaoRepository,
)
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
from app.services.financeiro_service import FinanceiroService
from app.services.plano_service import PlanoService


class FinanceiroFacade:
    """
    Facade que orquestra Fontes de Renda, Categorias, Constantes Recorrentes (Gastos Fixos),
    Cartões de Crédito, Transações (à vista e parceladas), Planos e Relatórios.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.transacao_repo = TransacaoRepository(session)
        self.categoria_repo = CategoriaRepository(session)
        self.cartao_repo = CartaoCreditoRepository(session)
        self.recorrente_repo = LancamentoRecorrenteRepository(session)
        self.emprestimo_repo = EmprestimoRepository(session)
        self.renda_repo = RendaRepository(session)
        self.service = FinanceiroService(
            transacao_repo=self.transacao_repo,
            categoria_repo=self.categoria_repo,
            cartao_repo=self.cartao_repo,
            recorrente_repo=self.recorrente_repo,
            emprestimo_repo=self.emprestimo_repo,
            renda_repo=self.renda_repo,
        )

    def _plano_service(self) -> Optional[PlanoService]:
        uid = self.session.info.get("usuario_id")
        if uid is not None:
            return PlanoService(self.session, uid)
        return None

    # Fontes de Renda do Usuário (Fixa & Variável)
    async def obter_resumo_rendas(self) -> RendaResumoResponse:
        return await self.service.obter_resumo_rendas()

    async def criar_renda(self, payload: RendaCreate) -> RendaRead:
        renda = await self.service.criar_renda(payload)
        return RendaRead.model_validate(renda)

    async def atualizar_renda(
        self, renda_id: int, payload: RendaUpdate
    ) -> RendaRead:
        renda = await self.service.atualizar_renda(renda_id, payload)
        return RendaRead.model_validate(renda)

    async def deletar_renda(self, renda_id: int) -> None:
        await self.service.remover_renda(renda_id)

    # Categorias
    async def listar_categorias(self) -> list[CategoriaRead]:
        itens = await self.categoria_repo.list_all(limit=200)
        return [CategoriaRead.model_validate(i) for i in itens]

    async def criar_categoria(self, payload: CategoriaCreate) -> CategoriaRead:
        cat = await self.categoria_repo.create(payload)
        return CategoriaRead.model_validate(cat)

    # Constantes / Perfil Financeiro (Lançamentos Recorrentes Fixos)
    async def listar_recorrentes(self) -> list[LancamentoRecorrenteRead]:
        itens = await self.recorrente_repo.list_all(limit=200)
        return [LancamentoRecorrenteRead.model_validate(i) for i in itens]

    async def criar_recorrente(
        self, payload: LancamentoRecorrenteCreate
    ) -> LancamentoRecorrenteRead:
        rec = await self.service.criar_recorrente(payload)
        return LancamentoRecorrenteRead.model_validate(rec)

    async def atualizar_recorrente(
        self, recorrente_id: int, payload: LancamentoRecorrenteUpdate
    ) -> LancamentoRecorrenteRead:
        rec = await self.service.atualizar_recorrente_parcial(recorrente_id, payload)
        return LancamentoRecorrenteRead.model_validate(rec)

    async def deletar_recorrente(self, recorrente_id: int) -> None:
        await self.service.remover_recorrente(recorrente_id)

    # Cartões de Crédito
    async def listar_cartoes(self) -> list[CartaoCreditoRead]:
        itens = await self.cartao_repo.list_all(limit=100)
        return [CartaoCreditoRead.model_validate(i) for i in itens]

    async def criar_cartao(self, payload: CartaoCreditoCreate) -> CartaoCreditoRead:
        ps = self._plano_service()
        if ps is not None:
            await ps.verificar_limite_cartoes()
        cartao = await self.cartao_repo.create(payload)
        return CartaoCreditoRead.model_validate(cartao)

    async def atualizar_cartao(
        self, cartao_id: int, payload: CartaoCreditoUpdate
    ) -> CartaoCreditoRead:
        cartao = await self.service.atualizar_cartao_parcial(cartao_id, payload)
        return CartaoCreditoRead.model_validate(cartao)

    async def deletar_cartao(self, cartao_id: int) -> None:
        await self.service.remover_cartao(cartao_id)

    # Transações
    async def listar_transacoes(
        self,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        tipo: Optional[TipoTransacao] = None,
        categoria_id: Optional[int] = None,
    ) -> list[TransacaoRead]:
        if mes is not None and ano is not None:
            await self.service.sincronizar_competencia(mes=mes, ano=ano)
        itens = await self.transacao_repo.listar_filtradas(
            mes=mes, ano=ano, tipo=tipo, categoria_id=categoria_id
        )
        return [TransacaoRead.model_validate(i) for i in itens]

    async def criar_transacao(self, payload: TransacaoCreate) -> TransacaoRead:
        criada = await self.service.registrar_transacao(payload)
        return TransacaoRead.model_validate(criada)

    async def atualizar_transacao(
        self, transacao_id: int, payload: TransacaoUpdate
    ) -> TransacaoRead:
        atualizada = await self.service.atualizar_transacao_parcial(transacao_id, payload)
        return TransacaoRead.model_validate(atualizada)

    async def deletar_transacao(
        self, transacao_id: int, excluir_todas_parcelas: bool = False
    ) -> None:
        await self.service.remover_transacao(
            transacao_id=transacao_id,
            excluir_todas_parcelas=excluir_todas_parcelas,
        )

    async def importar_extrato_csv(
        self, payload: ImportacaoExtratoCsvRequest
    ) -> ImportacaoExtratoCsvResponse:
        ps = self._plano_service()
        if ps is not None:
            await ps.verificar_limite_importacoes_mes()
        resultado = await self.service.importar_extrato_csv(payload)
        if ps is not None:
            tipo_imp = "PDF" if payload.conteudo_pdf_base64 else "CSV"
            await ps.registrar_importacao(tipo=tipo_imp, nome_arquivo=payload.nome_arquivo)
            await self.session.commit()
        return resultado

    # Relatórios e Inteligência Financeira
    async def obter_relatorio_mensal(
        self, mes: int, ano: int
    ) -> RelatorioMensalResponse:
        return await self.service.gerar_relatorio_mensal(mes=mes, ano=ano)
