import calendar
from collections import defaultdict
import asyncio
import base64
import csv
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import io
import re
from typing import Optional
import unicodedata
import uuid
import weakref
from fastapi import HTTPException, status
import pypdf

from app.models.cartao_credito import CartaoCredito
from app.models.recorrente import LancamentoRecorrente
from app.models.renda import Renda, TipoRenda
from app.models.transacao import TipoTransacao, Transacao
from app.repositories.financeiro_repositories import (
    CartaoCreditoRepository,
    CategoriaRepository,
    EmprestimoRepository,
    LancamentoRecorrenteRepository,
    RendaRepository,
    TransacaoRepository,
)
from app.schemas.cartao_credito import CartaoCreditoUpdate
from app.schemas.relatorio import (
    FaturaMesAnteriorItem,
    GastoCategoriaItem,
    Regra503020Resumo,
    RelatorioMensalResponse,
    SugestaoCorteItem,
)
from app.schemas.renda import (
    RendaCreate,
    RendaRead,
    RendaResumoResponse,
    RendaUpdate,
)
from app.schemas.transacao import (
    CategoriaCreate,
    ImportacaoExtratoCsvRequest,
    ImportacaoExtratoCsvResponse,
    ItemImportadoResumo,
    LancamentoRecorrenteCreate,
    LancamentoRecorrenteUpdate,
    TransacaoCreate,
    TransacaoUpdate,
)

CENTAVO = Decimal("0.01")
_SYNC_LOCKS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
    weakref.WeakKeyDictionary()
)


def _obter_sync_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _SYNC_LOCKS.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _SYNC_LOCKS[loop] = lock
    return lock

PALETA_CORES = [
    "#10b981",  # Verde Esmeralda (Prumo Primary)
    "#3b82f6",  # Azul Safira (Caixa / Conta)
    "#f59e0b",  # Âmbar Dourado (Crédito / Fatura)
    "#0d9488",  # Teal Profundo
    "#6366f1",  # Índigo
    "#8b5cf6",  # Violeta
    "#ec4899",  # Rosa
    "#ef4444",  # Coral / Alerta
    "#f97316",  # Laranja
]


def _adicionar_meses(data_base: date, meses_offset: int) -> date:
    mes_zero = (data_base.month - 1) + meses_offset
    novo_ano = data_base.year + (mes_zero // 12)
    novo_mes = (mes_zero % 12) + 1
    ultimo_dia = calendar.monthrange(novo_ano, novo_mes)[1]
    return date(novo_ano, novo_mes, min(data_base.day, ultimo_dia))


def _eh_ultimo_dia_do_mes(d: date) -> bool:
    ultimo_dia = calendar.monthrange(d.year, d.month)[1]
    return d.day == ultimo_dia


def _deslocar_credito_ultimo_dia(
    data_base: date,
    cartao_credito_id: Optional[int],
    aplicar_regra: bool = True,
) -> tuple[date, bool]:
    """
    Regra de negócio: transações de crédito realizadas no último dia do mês
    entram sempre na fatura/competência do mês seguinte (dia 01 do próximo mês).
    """
    if aplicar_regra and cartao_credito_id is not None and _eh_ultimo_dia_do_mes(data_base):
        prox = _adicionar_meses(data_base.replace(day=1), 1)
        return prox, True
    return data_base, False


def _normalizar_texto(txt: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", txt or "") if unicodedata.category(c) != "Mn"
    )
    return sem_acento.lower().strip()



class FinanceiroService:
    """
    Serviço de Regras de Negócio para:
    - Fontes de Renda do Usuário (Fixa materializada automaticamente no mês + Variável informativa)
    - Transações Variáveis (à vista ou parceladas) e Despesas Fixas (atreladas ao lançamento e repetidas todo mês)
    - Faturas de Cartão, Relatórios Consolidados e Motor de Sugestões de Corte de Gastos.
    """

    def __init__(
        self,
        transacao_repo: TransacaoRepository,
        categoria_repo: CategoriaRepository,
        cartao_repo: CartaoCreditoRepository,
        recorrente_repo: Optional[LancamentoRecorrenteRepository] = None,
        emprestimo_repo: Optional[EmprestimoRepository] = None,
        renda_repo: Optional[RendaRepository] = None,
    ) -> None:
        self.transacao_repo = transacao_repo
        self.categoria_repo = categoria_repo
        self.cartao_repo = cartao_repo
        self.recorrente_repo = recorrente_repo or LancamentoRecorrenteRepository(
            transacao_repo.session
        )
        self.emprestimo_repo = emprestimo_repo or EmprestimoRepository(
            transacao_repo.session
        )
        self.renda_repo = renda_repo or RendaRepository(
            transacao_repo.session
        )

    async def _obter_categoria_renda_id(self) -> int:
        cat = await self.categoria_repo.get_by_nome("Salário & Renda")
        if cat:
            return cat.id
        todas = await self.categoria_repo.list_all(limit=1)
        if todas:
            return todas[0].id
        nova = await self.categoria_repo.create(
            CategoriaCreate(nome="Salário & Renda", icone="💰")
        )
        return nova.id

    # --- Rendas do Usuário (Fixa & Variável) ---
    async def obter_resumo_rendas(self) -> RendaResumoResponse:
        itens = await self.renda_repo.listar_todas_ordenadas()
        rendas_dto = [RendaRead.model_validate(i) for i in itens]

        total_fixa = Decimal("0.00")
        total_variavel = Decimal("0.00")
        qtd_fixas = 0
        qtd_variaveis = 0

        for r in itens:
            if not r.ativo:
                continue
            val = Decimal(r.valor).quantize(CENTAVO)
            if r.tipo == TipoRenda.FIXA:
                total_fixa += val
                qtd_fixas += 1
            else:
                total_variavel += val
                qtd_variaveis += 1

        return RendaResumoResponse(
            rendas=rendas_dto,
            total_renda_fixa_mensal=total_fixa.quantize(CENTAVO),
            total_renda_variavel_estimada=total_variavel.quantize(CENTAVO),
            total_geral=(total_fixa + total_variavel).quantize(CENTAVO),
            quantidade_fixas_ativas=qtd_fixas,
            quantidade_variaveis_ativas=qtd_variaveis,
        )

    async def criar_renda(self, payload: RendaCreate) -> Renda:
        renda = await self.renda_repo.create(payload)
        if renda.ativo and renda.tipo == TipoRenda.FIXA:
            hoje = date.today()
            await self.sincronizar_competencia(mes=hoje.month, ano=hoje.year)
        return renda

    async def atualizar_renda(self, renda_id: int, payload: RendaUpdate) -> Renda:
        db_obj = await self.renda_repo.get_by_id(renda_id)
        if not db_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Fonte de renda não encontrada.",
            )
        atualizada = await self.renda_repo.update_partial(db_obj, payload)
        cat_id = await self._obter_categoria_renda_id()
        await self.renda_repo.propagar_atualizacao_para_transacoes(atualizada, cat_id)
        if atualizada.ativo and atualizada.tipo == TipoRenda.FIXA:
            hoje = date.today()
            await self.sincronizar_competencia(mes=hoje.month, ano=hoje.year)
        return atualizada

    async def remover_renda(self, renda_id: int) -> None:
        db_obj = await self.renda_repo.get_by_id(renda_id)
        if not db_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Fonte de renda não encontrada.",
            )
        await self.renda_repo.excluir_renda_e_transacoes(db_obj)

    # --- Sincronização Mensal Automática ---
    async def sincronizar_competencia(self, mes: int, ano: int) -> None:
        async with _obter_sync_lock():
            ultimo_dia = calendar.monthrange(ano, mes)[1]
            faturas_para_recalcular: set[int] = set()
            houve_insercao = False

            # 0. Materializar Rendas Fixas Ativas do Usuário (somente FIXA entra automaticamente no mês)
            rendas_fixas = await self.renda_repo.listar_fixas_ativas()
            if rendas_fixas:
                cat_renda_id = await self._obter_categoria_renda_id()
                for renda in rendas_fixas:
                    if (ano, mes) < (renda.data_inicio.year, renda.data_inicio.month):
                        continue
                    if renda.data_fim is not None and (ano, mes) > (
                        renda.data_fim.year,
                        renda.data_fim.month,
                    ):
                        continue

                    existente_renda = await self.transacao_repo.buscar_por_origem_no_mes(
                        mes=mes, ano=ano, origem_renda_id=renda.id
                    )
                    if existente_renda is not None:
                        continue

                    if "salario" in _normalizar_texto(renda.descricao):
                        trans_mes_atual = await self.transacao_repo.listar_filtradas(
                            mes=mes, ano=ano
                        )
                        sal_existente = next(
                            (
                                t
                                for t in trans_mes_atual
                                if t.tipo == TipoTransacao.RECEITA
                                and t.origem_renda_id is None
                                and "salario" in _normalizar_texto(t.descricao)
                            ),
                            None,
                        )
                        if sal_existente is not None:
                            sal_existente.origem_renda_id = renda.id
                            self.transacao_repo.session.add(sal_existente)
                            houve_insercao = True
                            continue

                    dia_rec = min(renda.dia_recebimento, ultimo_dia)
                    nova_renda_tx = Transacao(
                        descricao=renda.descricao,
                        valor=renda.valor,
                        data_competencia=date(ano, mes, dia_rec),
                        tipo=TipoTransacao.RECEITA,
                        efetivada=True,
                        categoria_id=cat_renda_id,
                        origem_renda_id=renda.id,
                    )
                    self.transacao_repo.session.add(nova_renda_tx)
                    houve_insercao = True

            # 1. Materializar Gastos Fixos Recorrentes
            recorrentes = await self.recorrente_repo.listar_ativos()
            for rec in recorrentes:
                if (ano, mes) < (rec.data_inicio.year, rec.data_inicio.month):
                    continue

                existente = await self.transacao_repo.buscar_por_origem_no_mes(
                    mes=mes, ano=ano, origem_recorrente_id=rec.id
                )
                if existente is not None:
                    continue

                fatura_id: Optional[int] = None
                if rec.cartao_credito_id is not None and rec.tipo != TipoTransacao.RECEITA:
                    cartao = await self.cartao_repo.get_by_id(rec.cartao_credito_id)
                    if cartao:
                        fatura = await self.cartao_repo.obter_ou_criar_fatura_aberta(
                            cartao=cartao, mes=mes, ano=ano
                        )
                        fatura_id = fatura.id
                        faturas_para_recalcular.add(fatura_id)

                dia_lanc = min(rec.dia_vencimento, ultimo_dia)
                nova = Transacao(
                    descricao=rec.descricao,
                    valor=rec.valor,
                    data_competencia=date(ano, mes, dia_lanc),
                    tipo=rec.tipo,
                    efetivada=True,
                    categoria_id=rec.categoria_id,
                    cartao_credito_id=rec.cartao_credito_id,
                    fatura_id=fatura_id,
                    origem_recorrente_id=rec.id,
                )
                self.transacao_repo.session.add(nova)
                houve_insercao = True

            # 2. Materializar Parcelas de Empréstimos em Andamento para o mês atual e seguintes
            emprestimos = await self.emprestimo_repo.list_all(limit=100)
            if emprestimos:
                cat_emp = await self.categoria_repo.get_by_nome("Moradia & Contas")
                if not cat_emp:
                    todas_cats = await self.categoria_repo.list_all(limit=1)
                    if todas_cats:
                        cat_emp = todas_cats[0]
                    else:
                        cat_emp = await self.categoria_repo.create(
                            CategoriaCreate(nome="Empréstimos & Financiamentos", icone="🏦")
                        )

                hoje = date.today()
                for emp in emprestimos:
                    # Se for Consignado / descontado direto no contracheque, NUNCA adiciona ao extrato do mês!
                    if emp.descontado_em_folha or "consignado" in emp.descricao.lower():
                        existente_consig = await self.transacao_repo.buscar_por_origem_no_mes(
                            mes=mes, ano=ano, origem_emprestimo_id=emp.id
                        )
                        if existente_consig is not None:
                            await self.transacao_repo.session.delete(existente_consig)
                            houve_insercao = True
                        continue

                    if emp.parcelas_restantes <= 0 or emp.saldo_devedor_atual <= Decimal("0.00"):
                        continue

                    ref_data = emp.data_proxima_parcela or hoje
                    delta_meses = (ano - ref_data.year) * 12 + (mes - ref_data.month)
                    if delta_meses < 0 or delta_meses >= emp.parcelas_restantes:
                        continue

                    existente_emp = await self.transacao_repo.buscar_por_origem_no_mes(
                        mes=mes, ano=ano, origem_emprestimo_id=emp.id
                    )
                    if existente_emp is not None:
                        continue

                    num_parcela = emp.parcela_atual_numero + delta_meses
                    dia_venc = min(emp.dia_vencimento, ultimo_dia)
                    nova_emp = Transacao(
                        descricao=f"🏦 {emp.descricao} (Parcela {num_parcela}/{emp.prazo_total})",
                        valor=emp.valor_parcela,
                        data_competencia=date(ano, mes, dia_venc),
                        tipo=TipoTransacao.DESPESA_FIXA,
                        efetivada=True,
                        categoria_id=cat_emp.id,
                        parcela_atual=num_parcela,
                        total_parcelas=emp.prazo_total,
                        origem_emprestimo_id=emp.id,
                    )
                    self.transacao_repo.session.add(nova_emp)
                    houve_insercao = True

            if houve_insercao:
                await self.transacao_repo.session.commit()

            for fat_id in faturas_para_recalcular:
                await self.cartao_repo.recalcular_fatura(fat_id)

    async def registrar_transacao(self, payload: TransacaoCreate) -> Transacao:
        """
        Registra um lançamento financeiro:
        - Se `tipo == DESPESA_FIXA` (e não for parcelamento finito), cria automaticamente a regra
          recorrente para que esse gasto fixo apareça em todos os meses seguintes sem redigitação!
        - Se `total_parcelas > 1`, distribui automaticamente as parcelas nos meses seguintes.
        """
        categoria = await self.categoria_repo.get_by_id(payload.categoria_id)
        if not categoria:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Categoria informada não existe.",
            )

        cartao = None
        if payload.cartao_credito_id is not None:
            cartao = await self.cartao_repo.get_by_id(payload.cartao_credito_id)
            if not cartao:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Cartão de crédito não encontrado.",
                )

        total_parcelas = max(1, int(payload.total_parcelas or 1))
        parcela_inicial = max(1, min(int(payload.parcela_inicial or 1), total_parcelas))

        # Regra: transações de crédito realizadas no último dia do mês entram sempre na fatura do mês seguinte
        data_competencia_base, _ = _deslocar_credito_ultimo_dia(
            data_base=payload.data_competencia,
            cartao_credito_id=payload.cartao_credito_id,
            aplicar_regra=True,
        )

        # Se for uma Despesa Fixa (1x recorrente mensal), atrela automaticamente à tabela de recorrentes!
        origem_recorrente_id: Optional[int] = None
        if payload.tipo == TipoTransacao.DESPESA_FIXA and total_parcelas == 1:
            rec = await self.recorrente_repo.create(
                LancamentoRecorrenteCreate(
                    descricao=payload.descricao,
                    valor=payload.valor,
                    dia_vencimento=data_competencia_base.day,
                    tipo=TipoTransacao.DESPESA_FIXA,
                    categoria_id=payload.categoria_id,
                    cartao_credito_id=payload.cartao_credito_id,
                    ativo=True,
                    data_inicio=data_competencia_base.replace(day=1),
                )
            )
            origem_recorrente_id = rec.id

        grupo_id = str(uuid.uuid4()) if total_parcelas > 1 else None
        faturas_afetadas: set[int] = set()
        primeira_transacao: Optional[Transacao] = None

        quantidade_a_gerar = (total_parcelas - parcela_inicial) + 1

        for offset in range(quantidade_a_gerar):
            num_parcela = parcela_inicial + offset
            data_parcela = _adicionar_meses(data_competencia_base, offset)

            fatura_id: Optional[int] = None
            if cartao is not None:
                fatura = await self.cartao_repo.obter_ou_criar_fatura_aberta(
                    cartao=cartao,
                    mes=data_parcela.month,
                    ano=data_parcela.year,
                )
                fatura_id = fatura.id
                faturas_afetadas.add(fatura_id)

            descricao_final = (
                f"{payload.descricao} ({num_parcela}/{total_parcelas})"
                if total_parcelas > 1
                else payload.descricao
            )

            nova = Transacao(
                descricao=descricao_final,
                valor=payload.valor,
                data_competencia=data_parcela,
                tipo=payload.tipo,
                efetivada=payload.efetivada,
                categoria_id=payload.categoria_id,
                cartao_credito_id=payload.cartao_credito_id,
                fatura_id=fatura_id,
                parcela_atual=num_parcela if total_parcelas > 1 else None,
                total_parcelas=total_parcelas if total_parcelas > 1 else None,
                grupo_parcelamento=grupo_id,
                origem_recorrente_id=origem_recorrente_id,
            )
            self.transacao_repo.session.add(nova)
            if primeira_transacao is None:
                primeira_transacao = nova

        await self.transacao_repo.session.commit()
        if primeira_transacao is not None:
            await self.transacao_repo.session.refresh(primeira_transacao)

        for fat_id in faturas_afetadas:
            await self.cartao_repo.recalcular_fatura(fat_id)

        assert primeira_transacao is not None
        return primeira_transacao

    async def atualizar_transacao_parcial(
        self, transacao_id: int, payload: TransacaoUpdate
    ) -> Transacao:
        db_obj = await self.transacao_repo.get_by_id(transacao_id)
        if not db_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transação não encontrada.",
            )
        fatura_antiga = db_obj.fatura_id

        dados_update = payload.model_dump(exclude_unset=True)
        if "cartao_credito_id" in dados_update:
            novo_cartao_id = dados_update["cartao_credito_id"]
            if novo_cartao_id is None:
                db_obj.fatura_id = None
            else:
                cartao = await self.cartao_repo.get_by_id(novo_cartao_id)
                if cartao:
                    data_ref = dados_update.get("data_competencia") or db_obj.data_competencia
                    fatura = await self.cartao_repo.obter_ou_criar_fatura_aberta(
                        cartao=cartao, mes=data_ref.month, ano=data_ref.year
                    )
                    db_obj.fatura_id = fatura.id

        atualizado = await self.transacao_repo.update_partial(db_obj, payload)

        # Se a transação for vinculada a um gasto fixo recorrente, propaga a edição para a regra fixa!
        if atualizado.origem_recorrente_id is not None:
            rec = await self.recorrente_repo.get_by_id(atualizado.origem_recorrente_id)
            if rec:
                rec.descricao = atualizado.descricao
                rec.valor = atualizado.valor
                rec.dia_vencimento = atualizado.data_competencia.day
                rec.tipo = atualizado.tipo
                rec.categoria_id = atualizado.categoria_id
                rec.cartao_credito_id = atualizado.cartao_credito_id
                self.recorrente_repo.session.add(rec)
                await self.recorrente_repo.session.commit()
                await self.recorrente_repo.propagar_atualizacao_para_transacoes(rec)
        elif atualizado.tipo == TipoTransacao.DESPESA_FIXA and atualizado.grupo_parcelamento is None:
            # Caso tenha sido transformada em Despesa Fixa durante a edição, cria a recorrência
            rec = await self.recorrente_repo.create(
                LancamentoRecorrenteCreate(
                    descricao=atualizado.descricao,
                    valor=atualizado.valor,
                    dia_vencimento=atualizado.data_competencia.day,
                    tipo=TipoTransacao.DESPESA_FIXA,
                    categoria_id=atualizado.categoria_id,
                    cartao_credito_id=atualizado.cartao_credito_id,
                    ativo=True,
                    data_inicio=atualizado.data_competencia.replace(day=1),
                )
            )
            atualizado.origem_recorrente_id = rec.id
            self.transacao_repo.session.add(atualizado)
            await self.transacao_repo.session.commit()

        if fatura_antiga:
            await self.cartao_repo.recalcular_fatura(fatura_antiga)
        if atualizado.fatura_id and atualizado.fatura_id != fatura_antiga:
            await self.cartao_repo.recalcular_fatura(atualizado.fatura_id)
        return atualizado

    async def remover_transacao(
        self, transacao_id: int, excluir_todas_parcelas: bool = False
    ) -> None:
        db_obj = await self.transacao_repo.get_by_id(transacao_id)
        if not db_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transação não encontrada.",
            )

        # Se for exclusão em série de compra parcelada
        if excluir_todas_parcelas and db_obj.grupo_parcelamento:
            faturas = await self.transacao_repo.excluir_grupo_parcelamento(
                db_obj.grupo_parcelamento
            )
            for fat_id in faturas:
                await self.cartao_repo.recalcular_fatura(fat_id)
            return

        # Se for uma Despesa Fixa recorrente e o usuário pediu para excluir o fixo (ou a transação fixa)
        if db_obj.origem_recorrente_id is not None and excluir_todas_parcelas:
            rec = await self.recorrente_repo.get_by_id(db_obj.origem_recorrente_id)
            if rec:
                await self.recorrente_repo.excluir_recorrente_e_filhos(rec)
                return

        fatura_id = db_obj.fatura_id
        await self.transacao_repo.delete(db_obj)
        if fatura_id:
            await self.cartao_repo.recalcular_fatura(fatura_id)

    async def atualizar_cartao_parcial(
        self, cartao_id: int, payload: CartaoCreditoUpdate
    ) -> CartaoCredito:
        cartao = await self.cartao_repo.get_by_id(cartao_id)
        if not cartao:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cartão de crédito não encontrado.",
            )
        return await self.cartao_repo.update_partial(cartao, payload)

    async def remover_cartao(self, cartao_id: int) -> None:
        cartao = await self.cartao_repo.get_by_id(cartao_id)
        if not cartao:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cartão de crédito não encontrado.",
            )
        await self.cartao_repo.excluir_cartao_e_filhos(cartao)

    # --- Constantes Recorrentes ---
    async def criar_recorrente(
        self, payload: LancamentoRecorrenteCreate
    ) -> LancamentoRecorrente:
        recorrente = await self.recorrente_repo.create(payload)
        hoje = date.today()
        await self.sincronizar_competencia(mes=hoje.month, ano=hoje.year)
        return recorrente

    async def atualizar_recorrente_parcial(
        self, recorrente_id: int, payload: LancamentoRecorrenteUpdate
    ) -> LancamentoRecorrente:
        rec = await self.recorrente_repo.get_by_id(recorrente_id)
        if not rec:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Constante recorrente não encontrada.",
            )
        atualizado = await self.recorrente_repo.update_partial(rec, payload)
        await self.recorrente_repo.propagar_atualizacao_para_transacoes(atualizado)
        return atualizado

    async def remover_recorrente(self, recorrente_id: int) -> None:
        rec = await self.recorrente_repo.get_by_id(recorrente_id)
        if not rec:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Constante recorrente não encontrada.",
            )
        await self.recorrente_repo.excluir_recorrente_e_filhos(rec)

    async def gerar_relatorio_mensal(
        self, mes: int, ano: int
    ) -> RelatorioMensalResponse:
        data_ant = _adicionar_meses(date(ano, mes, 1), -1)
        mes_anterior, ano_anterior = data_ant.month, data_ant.year

        data_prox = _adicionar_meses(date(ano, mes, 1), 1)
        proximo_mes, proximo_ano = data_prox.month, data_prox.year

        await self.sincronizar_competencia(mes=mes_anterior, ano=ano_anterior)
        await self.sincronizar_competencia(mes=mes, ano=ano)

        transacoes = await self.transacao_repo.listar_filtradas(mes=mes, ano=ano)
        transacoes_mes_anterior = await self.transacao_repo.listar_filtradas(
            mes=mes_anterior, ano=ano_anterior
        )
        cartoes = await self.cartao_repo.list_all(limit=100)
        mapa_cartoes = {c.id: c for c in cartoes}
        limite_total_cartoes = sum(
            (Decimal(c.limite_total).quantize(CENTAVO) for c in cartoes),
            Decimal("0.00"),
        ).quantize(CENTAVO)

        total_receitas = Decimal("0.00")
        despesas_fixas = Decimal("0.00")
        despesas_variaveis_vista = Decimal("0.00")

        despesas_cartao = Decimal("0.00")
        despesas_cartao_fixas = Decimal("0.00")
        despesas_cartao_variaveis_vista = Decimal("0.00")
        despesas_cartao_parceladas = Decimal("0.00")
        quantidade_compras_credito = 0

        def _novo_mapa_cat():
            return defaultdict(
                lambda: {
                    "nome": "Sem Categoria",
                    "icone": "📁",
                    "total": Decimal("0.00"),
                    "qtd": 0,
                }
            )

        agrupado_cat_debito_pix = _novo_mapa_cat()
        agrupado_cat_caixa_expandido = _novo_mapa_cat()
        agrupado_cat_credito = _novo_mapa_cat()

        for t in transacoes:
            valor = Decimal(t.valor).quantize(CENTAVO)
            if t.tipo == TipoTransacao.RECEITA:
                total_receitas += valor
            else:
                nome_cat = t.categoria.nome if t.categoria else "Sem Categoria"
                icone_cat = (t.categoria.icone if t.categoria else None) or "💳"

                if t.cartao_credito_id is not None:
                    # Compras no crédito realizadas em mes/ano (serão pagas em proximo_mes/proximo_ano)
                    despesas_cartao += valor
                    quantidade_compras_credito += 1
                    if t.tipo == TipoTransacao.DESPESA_FIXA:
                        despesas_cartao_fixas += valor
                    elif (t.total_parcelas or 1) > 1:
                        despesas_cartao_parceladas += valor
                    else:
                        despesas_cartao_variaveis_vista += valor

                    cat_cred = agrupado_cat_credito[t.categoria_id]
                    cat_cred["nome"] = nome_cat
                    cat_cred["icone"] = icone_cat
                    cat_cred["total"] += valor
                    cat_cred["qtd"] += 1
                else:
                    # Gastos no Débito / PIX em mes/ano (saem do caixa neste mês)
                    if t.tipo == TipoTransacao.DESPESA_FIXA:
                        despesas_fixas += valor
                    else:
                        despesas_variaveis_vista += valor

                    cat_deb = agrupado_cat_debito_pix[t.categoria_id]
                    cat_deb["nome"] = nome_cat
                    cat_deb["icone"] = icone_cat
                    cat_deb["total"] += valor
                    cat_deb["qtd"] += 1

                    cat_exp = agrupado_cat_caixa_expandido[t.categoria_id]
                    cat_exp["nome"] = nome_cat
                    cat_exp["icone"] = icone_cat
                    cat_exp["total"] += valor
                    cat_exp["qtd"] += 1

        # Calcular a Fatura do Mês Anterior (mes_anterior/ano_anterior) que é paga em mes/ano
        fatura_cartao_mes_anterior = Decimal("0.00")
        qtd_compras_mes_anterior = 0
        agrupado_faturas_ant_por_cartao: dict[int, dict] = defaultdict(
            lambda: {"valor": Decimal("0.00"), "qtd": 0}
        )

        for t_ant in transacoes_mes_anterior:
            if t_ant.tipo == TipoTransacao.RECEITA or t_ant.cartao_credito_id is None:
                continue
            val_ant = Decimal(t_ant.valor).quantize(CENTAVO)
            fatura_cartao_mes_anterior += val_ant
            qtd_compras_mes_anterior += 1

            info_c = agrupado_faturas_ant_por_cartao[t_ant.cartao_credito_id]
            info_c["valor"] += val_ant
            info_c["qtd"] += 1

            nome_cat_ant = t_ant.categoria.nome if t_ant.categoria else "Cartão de Crédito"
            icone_cat_ant = (t_ant.categoria.icone if t_ant.categoria else None) or "💳"
            cat_exp = agrupado_cat_caixa_expandido[t_ant.categoria_id]
            cat_exp["nome"] = nome_cat_ant
            cat_exp["icone"] = icone_cat_ant
            cat_exp["total"] += val_ant
            cat_exp["qtd"] += 1

        fatura_cartao_mes_anterior = fatura_cartao_mes_anterior.quantize(CENTAVO)
        ultimo_dia_mes_atual = calendar.monthrange(ano, mes)[1]

        faturas_mes_anterior_detalhe: list[FaturaMesAnteriorItem] = []
        # Garantir que cada cartão que teve compras no mês anterior (ou todos os cartões cadastrados) apareça no detalhe
        ids_cartoes_vistos: set[int] = set()
        for c_id, dados_f in agrupado_faturas_ant_por_cartao.items():
            ids_cartoes_vistos.add(c_id)
            cartao_obj = mapa_cartoes.get(c_id)
            dia_venc = cartao_obj.dia_vencimento if cartao_obj else 7
            dia_fech = cartao_obj.dia_fechamento if cartao_obj else 30
            nome_c = cartao_obj.nome if cartao_obj else f"Cartão #{c_id}"
            data_venc_mes = date(ano, mes, min(dia_venc, ultimo_dia_mes_atual))
            faturas_mes_anterior_detalhe.append(
                FaturaMesAnteriorItem(
                    cartao_id=c_id,
                    cartao_nome=nome_c,
                    mes_referencia=mes_anterior,
                    ano_referencia=ano_anterior,
                    dia_fechamento=dia_fech,
                    dia_vencimento=dia_venc,
                    data_vencimento_no_mes=data_venc_mes.isoformat(),
                    valor_fatura=dados_f["valor"].quantize(CENTAVO),
                    quantidade_lancamentos=dados_f["qtd"],
                )
            )

        for c in cartoes:
            if c.id not in ids_cartoes_vistos:
                data_venc_mes = date(ano, mes, min(c.dia_vencimento, ultimo_dia_mes_atual))
                faturas_mes_anterior_detalhe.append(
                    FaturaMesAnteriorItem(
                        cartao_id=c.id,
                        cartao_nome=c.nome,
                        mes_referencia=mes_anterior,
                        ano_referencia=ano_anterior,
                        dia_fechamento=c.dia_fechamento,
                        dia_vencimento=c.dia_vencimento,
                        data_vencimento_no_mes=data_venc_mes.isoformat(),
                        valor_fatura=Decimal("0.00"),
                        quantidade_lancamentos=0,
                    )
                )

        # No mapa resumido de Gasto Mensal (Caixa), a fatura do mês anterior entra como 1 categoria consolidada
        agrupado_cat_caixa_resumido = _novo_mapa_cat()
        for k, v in agrupado_cat_debito_pix.items():
            agrupado_cat_caixa_resumido[k] = dict(v)

        if fatura_cartao_mes_anterior > Decimal("0.00"):
            agrupado_cat_caixa_resumido[-1] = {
                "nome": f"Fatura Cartão (Ref. {mes_anterior:02d}/{ano_anterior})",
                "icone": "💳",
                "total": fatura_cartao_mes_anterior,
                "qtd": max(1, qtd_compras_mes_anterior),
            }

        despesas_debito_pix_total = (
            despesas_fixas + despesas_variaveis_vista
        ).quantize(CENTAVO)

        total_gasto_mensal_caixa = (
            despesas_debito_pix_total + fatura_cartao_mes_anterior
        ).quantize(CENTAVO)

        saldo_bancario_disponivel = (
            total_receitas - despesas_debito_pix_total
        ).quantize(CENTAVO)

        saldo_mensal_caixa = (
            total_receitas - total_gasto_mensal_caixa
        ).quantize(CENTAVO)

        total_despesas = total_gasto_mensal_caixa
        resultado_liquido_mensal = saldo_mensal_caixa

        taxa_poupanca_pct = (
            ((saldo_mensal_caixa / total_receitas) * Decimal("100.00")).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
            if total_receitas > Decimal("0.00")
            else Decimal("0.00")
        )

        comprometimento_renda_cartao_pct = (
            ((despesas_cartao / total_receitas) * Decimal("100.00")).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
            if total_receitas > Decimal("0.00")
            else Decimal("0.00")
        )

        def _montar_lista_categorias(
            mapa_cat: dict[int, dict], base_total_despesas: Decimal
        ) -> list[GastoCategoriaItem]:
            lista: list[GastoCategoriaItem] = []
            ordenados = sorted(
                mapa_cat.items(), key=lambda item: item[1]["total"], reverse=True
            )
            for idx, (cat_id, dados) in enumerate(ordenados):
                total_cat = dados["total"].quantize(CENTAVO)
                if total_cat <= Decimal("0.00"):
                    continue
                pct_desp = (
                    ((total_cat / base_total_despesas) * Decimal("100.00")).quantize(
                        CENTAVO, rounding=ROUND_HALF_UP
                    )
                    if base_total_despesas > Decimal("0.00")
                    else Decimal("0.00")
                )
                pct_rec = (
                    ((total_cat / total_receitas) * Decimal("100.00")).quantize(
                        CENTAVO, rounding=ROUND_HALF_UP
                    )
                    if total_receitas > Decimal("0.00")
                    else Decimal("0.00")
                )
                cor = "#f59e0b" if cat_id == -1 else PALETA_CORES[idx % len(PALETA_CORES)]
                lista.append(
                    GastoCategoriaItem(
                        categoria_id=cat_id,
                        categoria_nome=dados["nome"],
                        icone=dados["icone"],
                        total=total_cat,
                        percentual_despesas=pct_desp,
                        percentual_receitas=pct_rec,
                        quantidade_lancamentos=dados["qtd"],
                        cor=cor,
                    )
                )
            return lista

        gastos_por_categoria = _montar_lista_categorias(
            agrupado_cat_caixa_resumido, total_gasto_mensal_caixa
        )
        gastos_por_categoria_caixa_expandido = _montar_lista_categorias(
            agrupado_cat_caixa_expandido, total_gasto_mensal_caixa
        )
        gastos_por_categoria_credito = _montar_lista_categorias(
            agrupado_cat_credito, despesas_cartao.quantize(CENTAVO)
        )

        gastos_variaveis_total = (
            despesas_variaveis_vista + fatura_cartao_mes_anterior
        ).quantize(CENTAVO)

        fixos_pct = (
            ((despesas_fixas / total_receitas) * Decimal("100.00")).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
            if total_receitas > Decimal("0.00")
            else Decimal("0.00")
        )
        variaveis_pct = (
            ((gastos_variaveis_total / total_receitas) * Decimal("100.00")).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
            if total_receitas > Decimal("0.00")
            else Decimal("0.00")
        )
        poupanca_valor = max(Decimal("0.00"), saldo_mensal_caixa)
        poupanca_pct = max(Decimal("0.00"), taxa_poupanca_pct)

        regra_50_30_20 = Regra503020Resumo(
            gastos_fixos_valor=despesas_fixas,
            gastos_fixos_pct=fixos_pct,
            gastos_variaveis_valor=gastos_variaveis_total,
            gastos_variaveis_pct=variaveis_pct,
            reserva_poupanca_valor=poupanca_valor,
            reserva_poupanca_pct=poupanca_pct,
        )

        sugestoes = self._gerar_sugestoes_corte(
            total_receitas=total_receitas,
            total_despesas=total_gasto_mensal_caixa,
            despesas_fixas=despesas_fixas,
            gastos_variaveis_total=gastos_variaveis_total,
            despesas_cartao=fatura_cartao_mes_anterior
            if fatura_cartao_mes_anterior > Decimal("0.00")
            else despesas_cartao,
            gastos_por_categoria=gastos_por_categoria_caixa_expandido,
        )

        potencial_mensal = sum(
            (s.economia_mensal_estimada for s in sugestoes), Decimal("0.00")
        ).quantize(CENTAVO)
        potencial_anual = (potencial_mensal * Decimal("12")).quantize(CENTAVO)

        return RelatorioMensalResponse(
            mes=mes,
            ano=ano,
            mes_anterior=mes_anterior,
            ano_anterior=ano_anterior,
            proximo_mes=proximo_mes,
            proximo_ano=proximo_ano,
            total_receitas=total_receitas.quantize(CENTAVO),
            despesas_fixas=despesas_fixas.quantize(CENTAVO),
            despesas_variaveis_vista=despesas_variaveis_vista.quantize(CENTAVO),
            despesas_debito_pix_total=despesas_debito_pix_total,
            fatura_cartao_mes_anterior=fatura_cartao_mes_anterior,
            faturas_mes_anterior_detalhe=faturas_mes_anterior_detalhe,
            total_gasto_mensal_caixa=total_gasto_mensal_caixa,
            saldo_mensal_caixa=saldo_mensal_caixa,
            taxa_poupanca_caixa_pct=taxa_poupanca_pct,
            despesas_cartao_credito=despesas_cartao.quantize(CENTAVO),
            despesas_cartao_fixas=despesas_cartao_fixas.quantize(CENTAVO),
            despesas_cartao_variaveis_vista=despesas_cartao_variaveis_vista.quantize(CENTAVO),
            despesas_cartao_parceladas=despesas_cartao_parceladas.quantize(CENTAVO),
            quantidade_compras_credito=quantidade_compras_credito,
            comprometimento_renda_cartao_pct=comprometimento_renda_cartao_pct,
            limite_total_cartoes=limite_total_cartoes,
            total_despesas=total_despesas,
            saldo_bancario_disponivel=saldo_bancario_disponivel,
            resultado_liquido_mensal=resultado_liquido_mensal,
            taxa_poupanca_pct=taxa_poupanca_pct,
            regra_50_30_20=regra_50_30_20,
            gastos_por_categoria=gastos_por_categoria,
            gastos_por_categoria_caixa_expandido=gastos_por_categoria_caixa_expandido,
            gastos_por_categoria_credito=gastos_por_categoria_credito,
            sugestoes_corte=sugestoes,
            potencial_economia_mensal=potencial_mensal,
            potencial_economia_anual=potencial_anual,
        )

    @staticmethod
    def _gerar_sugestoes_corte(
        total_receitas: Decimal,
        total_despesas: Decimal,
        despesas_fixas: Decimal,
        gastos_variaveis_total: Decimal,
        despesas_cartao: Decimal,
        gastos_por_categoria: list[GastoCategoriaItem],
    ) -> list[SugestaoCorteItem]:
        sugestoes: list[SugestaoCorteItem] = []

        if total_despesas == Decimal("0.00"):
            return sugestoes

        if total_receitas > Decimal("0.00"):
            teto_variavel = (total_receitas * Decimal("0.30")).quantize(CENTAVO)
            if gastos_variaveis_total > teto_variavel:
                excesso = (gastos_variaveis_total - teto_variavel).quantize(CENTAVO)
                sugestoes.append(
                    SugestaoCorteItem(
                        titulo="Gastos Variáveis acima do teto de 30% (Regra 50-30-20)",
                        descricao=(
                            f"Seus gastos variáveis e de estilo de vida somam R$ {gastos_variaveis_total}, "
                            f"ultrapassando o limite saudável de 30% da sua renda (R$ {teto_variavel}). "
                            "Enxugar compras por impulso e entregas devolve fôlego imediato ao caixa."
                        ),
                        categoria_alvo="Estilo de Vida / Variáveis",
                        severidade="ALTA",
                        gasto_atual=gastos_variaveis_total,
                        meta_sugerida=teto_variavel,
                        economia_mensal_estimada=excesso,
                        economia_anual_estimada=(excesso * Decimal("12")).quantize(CENTAVO),
                    )
                )

        termos_discricionarios = (
            "lazer",
            "restaurante",
            "ifood",
            "delivery",
            "assinatura",
            "streaming",
            "compras",
            "vestuário",
            "bar",
        )
        for cat in gastos_por_categoria:
            nome_lower = cat.categoria_nome.lower()
            eh_discricionaria = any(t in nome_lower for t in termos_discricionarios)

            if eh_discricionaria and cat.total >= Decimal("150.00"):
                corte_pct = Decimal("0.25")
                economia = (cat.total * corte_pct).quantize(CENTAVO, rounding=ROUND_HALF_UP)
                meta = (cat.total - economia).quantize(CENTAVO)
                sugestoes.append(
                    SugestaoCorteItem(
                        titulo=f"Otimização em {cat.icone} {cat.categoria_nome} (-25%)",
                        descricao=(
                            f"A categoria '{cat.categoria_nome}' representa {cat.percentual_despesas}% "
                            f"das suas despesas no mês ({cat.quantidade_lancamentos} lançamentos). "
                            "Substituir 1 em cada 4 gastos ou revisar planos recorrentes gera economia direta."
                        ),
                        categoria_alvo=cat.categoria_nome,
                        severidade="MEDIA" if cat.percentual_despesas < Decimal("20.00") else "ALTA",
                        gasto_atual=cat.total,
                        meta_sugerida=meta,
                        economia_mensal_estimada=economia,
                        economia_anual_estimada=(economia * Decimal("12")).quantize(CENTAVO),
                    )
                )

        if total_despesas > Decimal("0.00"):
            pct_cartao = (despesas_cartao / total_despesas) * Decimal("100.00")
            if pct_cartao >= Decimal("40.00") and len(sugestoes) < 3:
                economia_cartao = (despesas_cartao * Decimal("0.15")).quantize(
                    CENTAVO, rounding=ROUND_HALF_UP
                )
                sugestoes.append(
                    SugestaoCorteItem(
                        titulo="Alta Concentração na Fatura do Cartão de Crédito",
                        descricao=(
                            f"{pct_cartao.quantize(CENTAVO)}% das suas saídas estão concentradas no cartão "
                            f"(R$ {despesas_cartao}). Definir um teto semanal para gastos variáveis no crédito "
                            "evita o efeito bola de neve na próxima fatura."
                        ),
                        categoria_alvo="Cartão de Crédito",
                        severidade="MEDIA",
                        gasto_atual=despesas_cartao,
                        meta_sugerida=(despesas_cartao - economia_cartao).quantize(CENTAVO),
                        economia_mensal_estimada=economia_cartao,
                        economia_anual_estimada=(economia_cartao * Decimal("12")).quantize(CENTAVO),
                    )
                )

        if not sugestoes and gastos_por_categoria:
            maior = gastos_por_categoria[0]
            economia = (maior.total * Decimal("0.10")).quantize(CENTAVO, rounding=ROUND_HALF_UP)
            sugestoes.append(
                SugestaoCorteItem(
                    titulo=f"Revisão de Contratos em {maior.icone} {maior.categoria_nome} (-10%)",
                    descricao=(
                        f"Sua maior categoria de custo é '{maior.categoria_nome}' ({maior.percentual_despesas}% do total). "
                        "Uma redução ou renegociação de 10% libera recursos para amortizar dívidas ou investir."
                    ),
                    categoria_alvo=maior.categoria_nome,
                    severidade="BAIXA",
                    gasto_atual=maior.total,
                    meta_sugerida=(maior.total - economia).quantize(CENTAVO),
                    economia_mensal_estimada=economia,
                    economia_anual_estimada=(economia * Decimal("12")).quantize(CENTAVO),
                )
            )

        return sugestoes

    # --- Importação Automática de Extrato CSV ou Fatura PDF ---
    async def importar_extrato_csv(
        self, payload: ImportacaoExtratoCsvRequest
    ) -> ImportacaoExtratoCsvResponse:
        """
        Analisa e importa automaticamente:
        - Arquivo CSV de Extrato de Conta Corrente (ex: Banco Inter) ou Fatura de Cartão.
        - Arquivo PDF de Fatura Fechada de Cartão de Crédito (ex: Banco Inter PDF).
        """
        if payload.conteudo_pdf_base64 or (
            payload.nome_arquivo and payload.nome_arquivo.lower().endswith(".pdf")
        ) or payload.modo_importacao == "FATURA_PDF":
            return await self._importar_fatura_pdf(payload)

        if not payload.conteudo_csv:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Envie o conteúdo do CSV ou um arquivo PDF de fatura válido.",
            )
        categorias = await self.categoria_repo.list_all(limit=200)
        mapa_categorias: dict[str, tuple[int, str]] = {
            _normalizar_texto(c.nome): (c.id, c.nome) for c in categorias
        }
        cat_padrao_id = categorias[0].id if categorias else 1
        cat_padrao_nome = categorias[0].nome if categorias else "Geral"

        def obter_cat(termo_busca: str) -> tuple[int, str]:
            t = _normalizar_texto(termo_busca)
            for k, val in mapa_categorias.items():
                if t in k or k in t:
                    return val
            return cat_padrao_id, cat_padrao_nome

        cartoes = await self.cartao_repo.list_all(limit=100)
        cartao_padrao: Optional[CartaoCredito] = None
        if payload.cartao_credito_id is not None:
            cartao_padrao = await self.cartao_repo.get_by_id(payload.cartao_credito_id)
        if cartao_padrao is None and cartoes:
            cartao_padrao = cartoes[0]

        linhas_brutas = payload.conteudo_csv.splitlines()
        delimitador = ";"
        idx_cabecalho = -1
        colunas_map: dict[str, int] = {}
        eh_fatura_cartao_detectado = payload.modo_importacao == "FATURA_CARTAO"

        for idx, linha in enumerate(linhas_brutas[:25]):
            linha_norm = _normalizar_texto(linha)
            if "fatura" in linha_norm and "cartao" in linha_norm:
                eh_fatura_cartao_detectado = True
            if "data" in linha_norm and "valor" in linha_norm:
                idx_cabecalho = idx
                delimitador = ";" if ";" in linha else ","
                partes = [ _normalizar_texto(p) for p in next(csv.reader([linha], delimiter=delimitador)) ]
                for c_idx, nome_col in enumerate(partes):
                    if "data" in nome_col and "data" not in colunas_map:
                        colunas_map["data"] = c_idx
                    elif any(k in nome_col for k in ("historico", "tipo", "movimentacao", "categoria")) and "historico" not in colunas_map:
                        colunas_map["historico"] = c_idx
                    elif any(k in nome_col for k in ("descricao", "estabelecimento", "lancamento", "titulo", "detalhe")) and "descricao" not in colunas_map:
                        colunas_map["descricao"] = c_idx
                    elif "parcela" in nome_col and "parcela" not in colunas_map:
                        colunas_map["parcela"] = c_idx
                    elif "valor" in nome_col and "valor" not in colunas_map:
                        colunas_map["valor"] = c_idx
                break

        # Caso não tenha cabeçalho explícito, tenta ler a partir da primeira linha que comece com data DD/MM/YYYY
        inicio_dados = idx_cabecalho + 1 if idx_cabecalho >= 0 else 0
        if not colunas_map:
            colunas_map = {"data": 0, "historico": 1, "descricao": 2, "valor": 3}

        linhas_dados = linhas_brutas[inicio_dados:]
        leitor = csv.reader(linhas_dados, delimiter=delimitador)

        itens_resumo: list[ItemImportadoResumo] = []
        faturas_afetadas: set[int] = set()
        meses_sincronizados: set[tuple[int, int]] = set()
        meses_afetados_str: set[str] = set()

        total_lidas = 0
        total_importados = 0
        total_ignorados = 0
        total_deslocados = 0

        for offset_idx, row in enumerate(leitor):
            num_linha = inicio_dados + offset_idx + 1
            if not row or all(not c.strip() for c in row):
                continue

            col_data_idx = colunas_map.get("data", 0)
            if col_data_idx >= len(row):
                continue

            raw_data = row[col_data_idx].strip()
            data_lanc: Optional[date] = None
            for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y"):
                try:
                    data_lanc = datetime.strptime(raw_data, fmt).date()
                    break
                except ValueError:
                    continue

            if data_lanc is None:
                continue

            # Encontrar valor
            col_valor_idx = colunas_map.get("valor", 3)
            if col_valor_idx >= len(row):
                continue
            raw_valor = row[col_valor_idx].strip()
            raw_valor_limpo = (
                raw_valor.replace("R$", "")
                .replace(" ", "")
                .replace("\u00a0", "")
            )
            if "," in raw_valor_limpo and "." in raw_valor_limpo:
                if raw_valor_limpo.rfind(",") > raw_valor_limpo.rfind("."):
                    raw_valor_limpo = raw_valor_limpo.replace(".", "").replace(",", ".")
                else:
                    raw_valor_limpo = raw_valor_limpo.replace(",", "")
            elif "," in raw_valor_limpo:
                raw_valor_limpo = raw_valor_limpo.replace(",", ".")

            try:
                valor_assinado = Decimal(raw_valor_limpo).quantize(CENTAVO)
            except Exception:
                continue

            if valor_assinado == Decimal("0.00"):
                continue

            total_lidas += 1

            historico = (
                row[colunas_map["historico"]].strip()
                if "historico" in colunas_map and colunas_map["historico"] < len(row)
                else ""
            )
            descricao_bruta = (
                row[colunas_map["descricao"]].strip()
                if "descricao" in colunas_map and colunas_map["descricao"] < len(row)
                else ""
            )

            # Monta descrição amigável
            descricao_limpa = re.sub(r"\s+", " ", descricao_bruta or historico).strip()
            # Limpa sufixos comuns de maquininha tipo "Saubelo Horizontbra" ou "Belo Horizontbra"
            descricao_limpa = re.sub(
                r"(?i)(saubelo\s+horizontbra|belo\s+horizontbra)$",
                "",
                descricao_limpa,
            ).strip()
            if not descricao_limpa:
                descricao_limpa = historico or "Lançamento Importado"

            hist_norm = _normalizar_texto(historico)
            desc_norm = _normalizar_texto(descricao_limpa)
            texto_completo_norm = f"{hist_norm} {desc_norm}"

            # 1. Identificar se é Pagamento de Fatura do Cartão no extrato da conta corrente
            eh_pagamento_fatura = (
                "pagamento fatura" in texto_completo_norm
                or "fatura cartao" in texto_completo_norm
                or ("pagamento efetuado" in hist_norm and "fatura" in desc_norm)
            )
            if eh_pagamento_fatura and payload.ignorar_fatura_cartao_no_extrato:
                total_ignorados += 1
                itens_resumo.append(
                    ItemImportadoResumo(
                        linha=num_linha,
                        data_original=data_lanc,
                        data_competencia_lancada=data_lanc,
                        historico=historico,
                        descricao=descricao_limpa,
                        valor=abs(valor_assinado),
                        tipo=TipoTransacao.DESPESA_VARIAVEL,
                        categoria_nome="Cartão de Crédito",
                        meio_pagamento="Débito / PIX",
                        deslocado_proximo_mes=False,
                        status="IGNORADO_PAGAMENTO_FATURA",
                        motivo="Pagamento de fatura ignorado para não duplicar com os lançamentos do cartão de crédito.",
                    )
                )
                continue

            # 2. Identificar se é transação de Cartão de Crédito vs Conta Corrente (Débito/PIX)
            eh_credito = False
            if payload.modo_importacao == "FATURA_CARTAO" or eh_fatura_cartao_detectado:
                eh_credito = True
            elif payload.modo_importacao == "CONTA_CORRENTE":
                eh_credito = "credito" in hist_norm and "debito" not in hist_norm
            else:
                # Modo AUTO
                if "credito" in hist_norm and "debito" not in hist_norm:
                    eh_credito = True

            # 3. Identificar Receita vs Despesa
            if eh_credito:
                # Em CSV de fatura de cartão, compras costumam vir positivas (ou negativas), e estornos/pagamentos com sinal inverso
                eh_receita = False
            else:
                eh_receita = valor_assinado > Decimal("0.00") or any(
                    k in hist_norm for k in ("salario", "pix recebido", "transferencia recebida", "rendimento", "portabilidade")
                )

            valor_abs = abs(valor_assinado).quantize(CENTAVO)
            cartao_id_final = cartao_padrao.id if (eh_credito and not eh_receita and cartao_padrao) else None

            # 4. Aplicar a regra do último dia do mês para transações no crédito!
            data_competencia_final, foi_deslocado = _deslocar_credito_ultimo_dia(
                data_base=data_lanc,
                cartao_credito_id=cartao_id_final,
                aplicar_regra=payload.regra_ultimo_dia_credito_proximo_mes,
            )
            if foi_deslocado:
                total_deslocados += 1

            # Garante que a competência alvo já esteja sincronizada com os recorrentes e contracheque
            chave_comp = (data_competencia_final.month, data_competencia_final.year)
            if chave_comp not in meses_sincronizados:
                await self.sincronizar_competencia(
                    mes=data_competencia_final.month,
                    ano=data_competencia_final.year,
                )
                meses_sincronizados.add(chave_comp)

            # 5. Classificar Categoria e Tipo (Receita, Fixa ou Variável)
            tipo_final, cat_id, cat_nome, nome_formatado = self._classificar_item_extrato(
                historico=historico,
                descricao=descricao_limpa,
                valor_abs=valor_abs,
                eh_receita=eh_receita,
                obter_cat=obter_cat,
            )

            meio_label = (
                f"Cartão ({cartao_padrao.nome})"
                if cartao_id_final and cartao_padrao
                else "Débito / PIX"
            )

            # 6. Verificar se é Salário do Contracheque ou Gasto Fixo já existente no mês
            transacoes_mes = await self.transacao_repo.listar_filtradas(
                mes=data_competencia_final.month,
                ano=data_competencia_final.year,
            )

            # Caso seja o Salário recebido no extrato e já exista o Salário Líquido (Contracheque) no mês:
            if eh_receita and ("salario" in texto_completo_norm or "portabilidade" in texto_completo_norm):
                trans_salario_existente = next(
                    (
                        t
                        for t in transacoes_mes
                        if t.tipo == TipoTransacao.RECEITA
                        and (
                            t.origem_recorrente_id is not None
                            or "salario" in _normalizar_texto(t.descricao)
                        )
                    ),
                    None,
                )
                if trans_salario_existente is not None and payload.ignorar_duplicados:
                    # Atualiza o lançamento do mês com o valor e data reais que caíram na conta!
                    trans_salario_existente.valor = valor_abs
                    trans_salario_existente.data_competencia = data_competencia_final
                    self.transacao_repo.session.add(trans_salario_existente)
                    await self.transacao_repo.session.flush()
                    meses_afetados_str.add(
                        f"{data_competencia_final.month:02d}/{data_competencia_final.year}"
                    )
                    total_importados += 1
                    itens_resumo.append(
                        ItemImportadoResumo(
                            linha=num_linha,
                            data_original=data_lanc,
                            data_competencia_lancada=data_competencia_final,
                            historico=historico,
                            descricao=trans_salario_existente.descricao,
                            valor=valor_abs,
                            tipo=TipoTransacao.RECEITA,
                            categoria_nome=cat_nome,
                            meio_pagamento=meio_label,
                            deslocado_proximo_mes=foi_deslocado,
                            status="IMPORTADO",
                            motivo=(
                                f"Salário do mês sincronizado com o valor real creditado em conta (R$ {valor_abs})."
                            ),
                        )
                    )
                    continue

            # Verificar duplicidade exata (mesma data de competência, mesmo valor e mesma descrição normalizada)
            # ou se já existe um gasto fixo no mês com exatamente o mesmo valor (ex: Aluguel R$ 2103,50 ou Condomínio R$ 630,00)
            duplicada = next(
                (
                    t
                    for t in transacoes_mes
                    if Decimal(t.valor).quantize(CENTAVO) == valor_abs
                    and (
                        (
                            t.data_competencia == data_competencia_final
                            and _normalizar_texto(t.descricao) == _normalizar_texto(nome_formatado)
                        )
                        or (
                            t.origem_recorrente_id is not None
                            and t.tipo != TipoTransacao.RECEITA
                            and t.cartao_credito_id == cartao_id_final
                        )
                    )
                ),
                None,
            )

            if duplicada is not None and payload.ignorar_duplicados:
                # Se era um gasto fixo materializado (ex: Aluguel no dia 05) e no extrato veio no dia 01,
                # atualizamos a data de competência do lançamento do mês para refletir o dia exato pago no extrato!
                if duplicada.origem_recorrente_id is not None and duplicada.data_competencia != data_competencia_final:
                    duplicada.data_competencia = data_competencia_final
                    self.transacao_repo.session.add(duplicada)
                    await self.transacao_repo.session.commit()

                total_ignorados += 1
                itens_resumo.append(
                    ItemImportadoResumo(
                        linha=num_linha,
                        data_original=data_lanc,
                        data_competencia_lancada=data_competencia_final,
                        historico=historico,
                        descricao=nome_formatado,
                        valor=valor_abs,
                        tipo=duplicada.tipo,
                        categoria_nome=cat_nome,
                        meio_pagamento=meio_label,
                        deslocado_proximo_mes=foi_deslocado,
                        status="IGNORADO_DUPLICADO",
                        motivo=f"Já registrado no mês como '{duplicada.descricao}' (R$ {duplicada.valor}).",
                    )
                )
                continue

            # Criar a transação
            fatura_id: Optional[int] = None
            if cartao_id_final is not None and cartao_padrao is not None:
                fatura = await self.cartao_repo.obter_ou_criar_fatura_aberta(
                    cartao=cartao_padrao,
                    mes=data_competencia_final.month,
                    ano=data_competencia_final.year,
                )
                fatura_id = fatura.id
                faturas_afetadas.add(fatura_id)

            # Se o gasto é Fixo (ex: Aluguel ou Condomínio) e já existe regra recorrente equivalente, vincula o origem_recorrente_id
            origem_rec_id: Optional[int] = None
            if tipo_final == TipoTransacao.DESPESA_FIXA:
                recorrentes_ativos = await self.recorrente_repo.listar_ativos()
                for rec_item in recorrentes_ativos:
                    if Decimal(rec_item.valor).quantize(CENTAVO) == valor_abs and rec_item.cartao_credito_id == cartao_id_final:
                        origem_rec_id = rec_item.id
                        break

            nova_transacao = Transacao(
                descricao=nome_formatado,
                valor=valor_abs,
                data_competencia=data_competencia_final,
                tipo=tipo_final,
                efetivada=True,
                categoria_id=cat_id,
                cartao_credito_id=cartao_id_final,
                fatura_id=fatura_id,
                origem_recorrente_id=origem_rec_id,
            )
            self.transacao_repo.session.add(nova_transacao)
            await self.transacao_repo.session.flush()

            total_importados += 1
            meses_afetados_str.add(f"{data_competencia_final.month:02d}/{data_competencia_final.year}")

            itens_resumo.append(
                ItemImportadoResumo(
                    linha=num_linha,
                    data_original=data_lanc,
                    data_competencia_lancada=data_competencia_final,
                    historico=historico,
                    descricao=nome_formatado,
                    valor=valor_abs,
                    tipo=tipo_final,
                    categoria_nome=cat_nome,
                    meio_pagamento=meio_label,
                    deslocado_proximo_mes=foi_deslocado,
                    status="IMPORTADO",
                    motivo=(
                        f"Crédito no último dia do mês ({data_lanc.strftime('%d/%m/%Y')}) → lançado na fatura {data_competencia_final.strftime('%m/%Y')}"
                        if foi_deslocado
                        else None
                    ),
                )
            )

        await self.transacao_repo.session.commit()

        for fat_id in faturas_afetadas:
            await self.cartao_repo.recalcular_fatura(fat_id)

        return ImportacaoExtratoCsvResponse(
            total_linhas_lidas=total_lidas,
            total_importados=total_importados,
            total_ignorados=total_ignorados,
            total_deslocados_proximo_mes=total_deslocados,
            meses_afetados=sorted(meses_afetados_str),
            itens=itens_resumo,
        )

    @staticmethod
    def _classificar_item_extrato(
        historico: str,
        descricao: str,
        valor_abs: Decimal,
        eh_receita: bool,
        obter_cat,
    ) -> tuple[TipoTransacao, int, str, str]:
        hist_n = _normalizar_texto(historico)
        desc_n = _normalizar_texto(descricao)
        full_n = f"{hist_n} {desc_n}"

        if eh_receita:
            cat_id, cat_nome = obter_cat("salario")
            if "salario" in full_n or "portabilidade" in full_n:
                return TipoTransacao.RECEITA, cat_id, cat_nome, f"Salário Recebido ({descricao or 'Portabilidade'})" if descricao else "Salário Recebido - Portabilidade"
            return TipoTransacao.RECEITA, cat_id, cat_nome, descricao

        # Regras inteligentes baseadas nas descrições reais do usuário
        if "thalita ramos sampaio" in desc_n or "aluguel" in full_n:
            cat_id, cat_nome = obter_cat("moradia")
            return TipoTransacao.DESPESA_FIXA, cat_id, cat_nome, f"Aluguel ({descricao})"
        if "cond do edificio" in desc_n or "condominio" in full_n or "rio tapajos" in desc_n:
            cat_id, cat_nome = obter_cat("moradia")
            return TipoTransacao.DESPESA_FIXA, cat_id, cat_nome, f"Condomínio ({descricao})"
        if "consorcio cemig" in desc_n or "cemig sim" in desc_n:
            cat_id, cat_nome = obter_cat("moradia")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, f"Cemig SIM GD ({descricao})"
        if "cemig distribuicao" in desc_n or "cemig" in desc_n:
            cat_id, cat_nome = obter_cat("moradia")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, f"Cemig Energia ({descricao})"
        if "telefonica" in desc_n or "vivo" in desc_n:
            cat_id, cat_nome = obter_cat("moradia")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, f"Vivo / Telefônica ({descricao})"
        if "claro" in desc_n:
            cat_id, cat_nome = obter_cat("moradia")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, "Claro"
        if "estacio" in desc_n or "universidade" in desc_n or "faculdade" in desc_n:
            cat_id, cat_nome = obter_cat("educacao")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, f"Estácio ({descricao})"
        if any(k in desc_n for k in ("petsupermarket", "doglife", "lifepla", "cao e gato", "petz", "cobasi", "pet ")):
            cat_id, cat_nome = obter_cat("pet")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, descricao
        if any(
            k in desc_n
            for k in (
                "restaurante",
                "ifood",
                "ifd*",
                "99food",
                "lanchonete",
                "pizzari",
                "pamonharia",
                "doces",
                "cantinho dada",
                "bar ",
                "cafe",
                "sorvete",
                "salgado",
            )
        ):
            cat_id, cat_nome = obter_cat("restaurantes")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, descricao
        if any(
            k in desc_n
            for k in (
                "assai",
                "supermercado",
                "mercado",
                "atacadista",
                "carrefour",
                "padaria",
                "comercial bahia",
                "epa",
                "verdemar",
            )
        ):
            cat_id, cat_nome = obter_cat("supermercado")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, descricao
        if any(
            k in desc_n
            for k in (
                "metro",
                "uberrides",
                "dl*uber",
                "uber",
                "99app",
                "combustivel",
                "posto",
                "estacionamento",
            )
        ) and "uber *one" not in desc_n:
            cat_id, cat_nome = obter_cat("transporte")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, descricao
        if any(
            k in desc_n
            for k in (
                "drogaria",
                "farmacia",
                "nutrifarma",
                "raia",
                "araujo",
                "academia",
                "saude",
                "ozivy",
                "remedio",
            )
        ):
            cat_id, cat_nome = obter_cat("saude")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, descricao
        if "seguro cartao" in desc_n:
            cat_id, cat_nome = obter_cat("seguro")
            return TipoTransacao.DESPESA_FIXA, cat_id, cat_nome, descricao
        if any(
            k in desc_n
            for k in (
                "youtube",
                "google",
                "hbo",
                "helphbomax",
                "anthropic",
                "claude",
                "uber *one",
                "netflix",
                "spotify",
                "souzones",
                "streaming",
            )
        ):
            cat_id, cat_nome = obter_cat("assinaturas")
            return TipoTransacao.DESPESA_FIXA, cat_id, cat_nome, descricao
        if any(
            k in desc_n
            for k in (
                "cinema",
                "multiplex",
                "airbnb",
                "viagem",
                "ingresso",
                "lazer",
            )
        ):
            cat_id, cat_nome = obter_cat("lazer")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, descricao
        if any(
            k in desc_n
            for k in (
                "amazon",
                "aliexpress",
                "mercado livre",
                "shopee",
                "magalu",
                "compras",
            )
        ):
            cat_id, cat_nome = obter_cat("compras")
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, descricao

        # Fallback: PIX enviado / Compra no débito ou crédito genérica
        cat_id, cat_nome = obter_cat("compras")
        if "pix enviado" in hist_n:
            return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, f"Pix: {descricao}"
        return TipoTransacao.DESPESA_VARIAVEL, cat_id, cat_nome, descricao

    async def _importar_fatura_pdf(
        self, payload: ImportacaoExtratoCsvRequest
    ) -> ImportacaoExtratoCsvResponse:
        """
        Extrai e lança automaticamente todas as compras de uma Fatura de Cartão de Crédito em PDF (ex: Banco Inter).
        - Identifica a competência da fatura pelo cabeçalho/nome do arquivo ou pelas datas das compras.
        - Ignora a seção 'Próxima fatura' e linhas de 'PAGAMENTO ON LINE' (+ R$).
        - Respeita a regra de compras do último dia do mês anterior (ex: 31/08 entra na fatura de 09/2026).
        - Evita duplicar compras já cadastradas naquela fatura/competência.
        """
        if not payload.conteudo_pdf_base64:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Conteúdo PDF (base64) não informado.",
            )

        raw_b64 = payload.conteudo_pdf_base64.strip()
        if "," in raw_b64 and raw_b64.startswith("data:"):
            raw_b64 = raw_b64.split(",", 1)[1]

        try:
            pdf_bytes = base64.b64decode(raw_b64)
            reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Não foi possível ler o arquivo PDF da fatura: {exc}",
            )

        categorias = await self.categoria_repo.list_all(limit=200)
        mapa_categorias: dict[str, tuple[int, str]] = {
            _normalizar_texto(c.nome): (c.id, c.nome) for c in categorias
        }
        cat_padrao_id = categorias[0].id if categorias else 1
        cat_padrao_nome = categorias[0].nome if categorias else "Geral"

        def obter_cat(termo_busca: str) -> tuple[int, str]:
            t = _normalizar_texto(termo_busca)
            for k, val in mapa_categorias.items():
                if t in k or k in t:
                    return val
            return cat_padrao_id, cat_padrao_nome

        cartoes = await self.cartao_repo.list_all(limit=100)
        cartao_padrao: Optional[CartaoCredito] = None
        if payload.cartao_credito_id is not None:
            cartao_padrao = await self.cartao_repo.get_by_id(payload.cartao_credito_id)
        if cartao_padrao is None and cartoes:
            cartao_padrao = cartoes[0]
        if cartao_padrao is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cadastre pelo menos um cartão de crédito antes de importar faturas PDF.",
            )

        texto_paginas: list[str] = []
        for page in reader.pages:
            texto_paginas.append(page.extract_text() or "")
        texto_completo = "\n".join(texto_paginas)

        # 1. Descobrir o mês/ano de competência da fatura fechada:
        # Ex: pelo nome do arquivo "fatura-inter-2026-09.pdf" -> 09/2026
        # ou pelo "DATA PROCESSAMENTO / DATA DOCUMENTO 30/09/2026"
        # ou pela "Data de Vencimento 07/10/2026" (se vence até dia 15, a competência de gastos é o mês anterior ao vencimento)
        comp_ano: Optional[int] = None
        comp_mes: Optional[int] = None

        if payload.nome_arquivo:
            m_nome = re.search(r"(20\d{2})[-_](\d{2})", payload.nome_arquivo)
            if m_nome:
                comp_ano = int(m_nome.group(1))
                comp_mes = int(m_nome.group(2))

        if comp_ano is None or comp_mes is None:
            m_doc = re.search(
                r"DATA\s+DOCUMENTO\s+(\d{2})/(\d{2})/(20\d{2})",
                texto_completo,
                re.IGNORECASE,
            )
            if m_doc:
                comp_mes = int(m_doc.group(2))
                comp_ano = int(m_doc.group(3))

        if comp_ano is None or comp_mes is None:
            m_venc = re.search(
                r"Data\s+de\s+Vencimento\s+(\d{2})/(\d{2})/(20\d{2})",
                texto_completo,
                re.IGNORECASE,
            )
            if m_venc:
                dia_v = int(m_venc.group(1))
                mes_v = int(m_venc.group(2))
                ano_v = int(m_venc.group(3))
                if dia_v <= 15:
                    d_ant = _adicionar_meses(date(ano_v, mes_v, 1), -1)
                    comp_mes, comp_ano = d_ant.month, d_ant.year
                else:
                    comp_mes, comp_ano = mes_v, ano_v

        meses_pt = {
            "jan": 1,
            "fev": 2,
            "mar": 3,
            "abr": 4,
            "mai": 5,
            "jun": 6,
            "jul": 7,
            "ago": 8,
            "set": 9,
            "out": 10,
            "nov": 11,
            "dez": 12,
        }

        # Regex para capturar linhas de despesa do PDF do Inter:
        # Ex: "31 de ago. 2026 ASSAI ATACADISTA LJ287 - R$ 13,49"
        # Ex: "01 de set. 2026 PAGAMENTO ON LINE - + R$ 2.205,71"
        padrao_linha_inter = re.compile(
            r"^(\d{2})\s+de\s+([a-zç]{3})\.?\s+(20\d{2})\s+(.+?)\s+-\s+(\+\s*)?R\$\s*([\d\.,]+)$",
            re.IGNORECASE,
        )

        linhas_extraidas: list[tuple[int, date, str, Decimal, bool, str]] = []
        cartao_final_atual = "Cartão"
        num_linha_global = 0

        for page_text in texto_paginas:
            # Se a página contém "Próxima fatura", cortamos tudo a partir de "Próxima fatura"
            # para não importar parcelas que só cairão na fatura do mês seguinte!
            idx_prox = page_text.find("Próxima fatura")
            if idx_prox != -1:
                page_text = page_text[:idx_prox]

            for raw_line in page_text.splitlines():
                num_linha_global += 1
                line = raw_line.strip()
                if not line:
                    continue

                m_cartao = re.match(r"^CARTÃO\s+(\d{4}\*+\d{4})", line, re.IGNORECASE)
                if m_cartao:
                    cartao_final_atual = f"Cartão {m_cartao.group(1)}"
                    continue

                m_item = padrao_linha_inter.match(line)
                if not m_item:
                    continue

                dia_i = int(m_item.group(1))
                mes_str = _normalizar_texto(m_item.group(2))[:3]
                ano_i = int(m_item.group(3))
                movimentacao = re.sub(r"\s+", " ", m_item.group(4)).strip()
                eh_credito_pagamento = bool(m_item.group(5))
                valor_str = m_item.group(6).replace(".", "").replace(",", ".")

                mes_i = meses_pt.get(mes_str)
                if not mes_i:
                    continue

                try:
                    data_compra = date(ano_i, mes_i, dia_i)
                    valor_dec = Decimal(valor_str).quantize(CENTAVO)
                except Exception:
                    continue

                linhas_extraidas.append(
                    (
                        num_linha_global,
                        data_compra,
                        movimentacao,
                        valor_dec,
                        eh_credito_pagamento,
                        cartao_final_atual,
                    )
                )

        # Se não detectou competência pelo cabeçalho, usa o mês mais frequente nas compras da fatura
        if (comp_ano is None or comp_mes is None) and linhas_extraidas:
            contagem_meses: dict[tuple[int, int], int] = defaultdict(int)
            for _, d_c, _, _, eh_pag, _ in linhas_extraidas:
                if not eh_pag:
                    contagem_meses[(d_c.year, d_c.month)] += 1
            if contagem_meses:
                comp_ano, comp_mes = max(contagem_meses.items(), key=lambda x: x[1])[0]

        if comp_ano is None or comp_mes is None:
            hoje = date.today()
            comp_ano, comp_mes = hoje.year, hoje.month

        # Sincronizar competência da fatura antes de verificar duplicidades
        await self.sincronizar_competencia(mes=comp_mes, ano=comp_ano)
        fatura_alvo = await self.cartao_repo.obter_ou_criar_fatura_aberta(
            cartao=cartao_padrao, mes=comp_mes, ano=comp_ano
        )

        transacoes_mes = list(
            await self.transacao_repo.listar_filtradas(mes=comp_mes, ano=comp_ano)
        )
        # Se houver um lançamento único consolidado provisório naquela fatura e o PDF detalhado está sendo importado, remove o consolidado para dar lugar aos itens detalhados
        if linhas_extraidas:
            for t_old in list(transacoes_mes):
                if t_old.cartao_credito_id == cartao_padrao.id and "(consolidado)" in (t_old.descricao or "").lower():
                    await self.transacao_repo.session.delete(t_old)
                    transacoes_mes.remove(t_old)

        itens_resumo: list[ItemImportadoResumo] = []
        total_lidas = len(linhas_extraidas)
        total_importados = 0
        total_ignorados = 0
        total_deslocados = 0

        ultimo_dia_comp = calendar.monthrange(comp_ano, comp_mes)[1]

        for (
            num_linha,
            data_compra,
            movimentacao,
            valor_dec,
            eh_credito_pagamento,
            cartao_sub,
        ) in linhas_extraidas:
            mov_norm = _normalizar_texto(movimentacao)

            # Ignorar linha de pagamento da fatura anterior ("PAGAMENTO ON LINE + R$ 2.205,71")
            if eh_credito_pagamento or "pagamento on line" in mov_norm or "pagamento de fatura" in mov_norm:
                total_ignorados += 1
                itens_resumo.append(
                    ItemImportadoResumo(
                        linha=num_linha,
                        data_original=data_compra,
                        data_competencia_lancada=data_compra,
                        historico=cartao_sub,
                        descricao=movimentacao,
                        valor=valor_dec,
                        tipo=TipoTransacao.RECEITA,
                        categoria_nome="Pagamento de Fatura",
                        meio_pagamento=f"Cartão ({cartao_padrao.nome})",
                        deslocado_proximo_mes=False,
                        status="IGNORADO_PAGAMENTO_FATURA",
                        motivo="Crédito de pagamento da fatura anterior ignorado.",
                    )
                )
                continue

            # Determinar a data de competência dentro do mês da fatura fechada:
            # - Se a compra ocorreu no próprio mês da fatura (ex: setembro/2026), mantém o dia original.
            # - Se a compra ocorreu no último dia do mês anterior (ex: 31/08/2026) ou é parcela de mês anterior (ex: 13/08, 30/08),
            #   ela pertence a esta fatura fechada (09/2026) e sua competência no mês da fatura fica no dia 01 (ou no mesmo dia da parcela)!
            foi_deslocado = False
            if (data_compra.year, data_compra.month) != (comp_ano, comp_mes):
                foi_deslocado = True
                total_deslocados += 1
                if _eh_ultimo_dia_do_mes(data_compra):
                    data_competencia_final = date(comp_ano, comp_mes, 1)
                else:
                    # Parcela de compra feita em mês anterior ou fim de semana de fechamento (ex: 30/08)
                    dia_ref = 1 if data_compra.day >= 29 else min(data_compra.day, ultimo_dia_comp)
                    data_competencia_final = date(comp_ano, comp_mes, dia_ref)
            else:
                data_competencia_final = data_compra

            # Extrair metadados de parcela se houver "(Parcela 01 de 03)"
            parcela_atual: Optional[int] = None
            total_parcelas: Optional[int] = None
            m_parc = re.search(
                r"\(Parcela\s+(\d{1,2})\s+de\s+(\d{1,2})\)",
                movimentacao,
                re.IGNORECASE,
            )
            if m_parc:
                parcela_atual = int(m_parc.group(1))
                total_parcelas = int(m_parc.group(2))

            tipo_final, cat_id, cat_nome, nome_formatado = self._classificar_item_extrato(
                historico=cartao_sub,
                descricao=movimentacao,
                valor_abs=valor_dec,
                eh_receita=False,
                obter_cat=obter_cat,
            )

            meio_label = f"Cartão ({cartao_padrao.nome} • {cartao_sub.replace('Cartão ', '')})"

            # Verificar se já existe lançamento equivalente no cartão neste mês:
            # 1) Mesma descrição normalizada, mesma data e mesmo valor
            # 2) Ou um gasto fixo / parcelado já materializado no cartão com o mesmo valor (ex: Seguro Cartão R$ 3,90, Academia R$ 159,90, Viagem Airbnb R$ 157,85)
            duplicada = next(
                (
                    t
                    for t in transacoes_mes
                    if t.cartao_credito_id == cartao_padrao.id
                    and Decimal(t.valor).quantize(CENTAVO) == valor_dec
                    and (
                        (
                            t.data_competencia == data_competencia_final
                            and _normalizar_texto(t.descricao) == _normalizar_texto(nome_formatado)
                        )
                        or (
                            t.origem_recorrente_id is not None
                            and t.data_competencia.day == data_competencia_final.day
                        )
                        or (
                            t.grupo_parcelamento is not None
                            and parcela_atual is not None
                        )
                    )
                ),
                None,
            )

            if duplicada is not None and payload.ignorar_duplicados:
                # Remove da lista em memória para que se houver 2 compras legítimas de mesmo valor no mesmo dia (mas diferentes), apenas 1 dê match por objeto
                transacoes_mes.remove(duplicada)
                total_ignorados += 1
                itens_resumo.append(
                    ItemImportadoResumo(
                        linha=num_linha,
                        data_original=data_compra,
                        data_competencia_lancada=data_competencia_final,
                        historico=cartao_sub,
                        descricao=nome_formatado,
                        valor=valor_dec,
                        tipo=duplicada.tipo,
                        categoria_nome=cat_nome,
                        meio_pagamento=meio_label,
                        deslocado_proximo_mes=foi_deslocado,
                        status="IGNORADO_DUPLICADO",
                        motivo=f"Já consta na fatura do mês como '{duplicada.descricao}' (R$ {duplicada.valor}).",
                    )
                )
                continue

            nova_transacao = Transacao(
                descricao=nome_formatado,
                valor=valor_dec,
                data_competencia=data_competencia_final,
                tipo=tipo_final,
                efetivada=True,
                categoria_id=cat_id,
                cartao_credito_id=cartao_padrao.id,
                fatura_id=fatura_alvo.id,
                parcela_atual=parcela_atual,
                total_parcelas=total_parcelas,
            )
            self.transacao_repo.session.add(nova_transacao)
            await self.transacao_repo.session.flush()
            transacoes_mes.append(nova_transacao)

            total_importados += 1
            itens_resumo.append(
                ItemImportadoResumo(
                    linha=num_linha,
                    data_original=data_compra,
                    data_competencia_lancada=data_competencia_final,
                    historico=cartao_sub,
                    descricao=nome_formatado,
                    valor=valor_dec,
                    tipo=tipo_final,
                    categoria_nome=cat_nome,
                    meio_pagamento=meio_label,
                    deslocado_proximo_mes=foi_deslocado,
                    status="IMPORTADO",
                    motivo=(
                        f"Compra de {data_compra.strftime('%d/%m/%Y')} incluída na fatura {comp_mes:02d}/{comp_ano}"
                        if foi_deslocado
                        else None
                    ),
                )
            )

        await self.transacao_repo.session.commit()
        await self.cartao_repo.recalcular_fatura(fatura_alvo.id)

        return ImportacaoExtratoCsvResponse(
            total_linhas_lidas=total_lidas,
            total_importados=total_importados,
            total_ignorados=total_ignorados,
            total_deslocados_proximo_mes=total_deslocados,
            meses_afetados=[f"{comp_mes:02d}/{comp_ano}"],
            itens=itens_resumo,
        )


