from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text

from app.core.database import AsyncSessionLocal, Base, engine
from app.facades.financeiro_facade import FinanceiroFacade
from app.models.cartao_credito import CartaoCredito
from app.models.contracheque import NaturezaRubrica, RubricaContracheque
from app.models.emprestimo import Emprestimo
from app.models.recorrente import LancamentoRecorrente
from app.models.transacao import Categoria, TipoTransacao
from app.routers import emprestimos, financeiro
from app.schemas.cartao_credito import CartaoCreditoCreate
from app.schemas.contracheque import RubricaContrachequeCreate
from app.schemas.transacao import (
    CategoriaCreate,
    LancamentoRecorrenteCreate,
)


async def seed_dados_iniciais() -> None:
    """Popula categorias, rubricas do Contracheque SouGov, constantes recorrentes, cartões e exemplos."""
    async with AsyncSessionLocal() as session:
        facade = FinanceiroFacade(session)
        hoje = date.today()
        ano, mes = hoje.year, hoje.month

        res_cat = await session.execute(select(Categoria))
        categorias_existentes = res_cat.scalars().all()
        mapa_cat: dict[str, int] = {c.nome: c.id for c in categorias_existentes}

        if not mapa_cat:
            categorias_iniciais = [
                ("Salário & Renda", "💰"),
                ("Moradia & Contas", "🏠"),
                ("Supermercado", "🛒"),
                ("Restaurantes & iFood", "🍔"),
                ("Transporte & Combustível", "🚗"),
                ("Lazer & Viagens", "🎉"),
                ("Assinaturas & Streaming", "📺"),
                ("Saúde & Farmácia", "💊"),
                ("Educação", "📚"),
            ]
            for nome, icone in categorias_iniciais:
                c = await facade.criar_categoria(CategoriaCreate(nome=nome, icone=icone))
                mapa_cat[nome] = c.id

        # Garante a constante recorrente de Salário se a tabela estiver vazia (sem adicionar despesas fictícias)
        res_rec = await session.execute(select(LancamentoRecorrente))
        if res_rec.scalars().first() is None:
            cat_renda = mapa_cat.get("Salário & Renda", 1)
            await facade.criar_recorrente(
                LancamentoRecorrenteCreate(
                    descricao="Salário Líquido (Contracheque)",
                    valor=Decimal("6468.66"),
                    dia_vencimento=5,
                    tipo=TipoTransacao.RECEITA,
                    categoria_id=cat_renda,
                    data_inicio=date(ano, 1, 1),
                )
            )

        # Popula o Contracheque padrão SouGov exatamente com os dados da imagem do usuário
        res_cc = await session.execute(select(RubricaContracheque))
        if res_cc.scalars().first() is None:
            rubricas_sougov = [
                # (+) Rendimentos (Total Bruto: R$ 10.811,71)
                RubricaContrachequeCreate(
                    descricao="SALARIO - CLT",
                    natureza=NaturezaRubrica.RENDIMENTO,
                    valor=Decimal("10600.14"),
                    ordem=1,
                ),
                RubricaContrachequeCreate(
                    descricao="RESSARC. ASSISTENCIA A SAUDE",
                    natureza=NaturezaRubrica.RENDIMENTO,
                    valor=Decimal("211.57"),
                    ordem=2,
                ),
                # (-) Descontos (Total Descontos: R$ 4.343,05)
                RubricaContrachequeCreate(
                    descricao="MENSALIDADE SINDICAL - SINDSEP",
                    natureza=NaturezaRubrica.DESCONTO,
                    valor=Decimal("106.00"),
                    ordem=1,
                ),
                RubricaContrachequeCreate(
                    descricao="EMPREST BCO OFICIAL - BCO BRAS",
                    natureza=NaturezaRubrica.DESCONTO,
                    valor=Decimal("1514.40"),
                    ordem=2,
                ),
                RubricaContrachequeCreate(
                    descricao="PREVIDENCIA SOCIAL",
                    natureza=NaturezaRubrica.DESCONTO,
                    valor=Decimal("988.07"),
                    ordem=3,
                ),
                RubricaContrachequeCreate(
                    descricao="IMPOSTO DE RENDA RETIDO FONTE",
                    natureza=NaturezaRubrica.DESCONTO,
                    valor=Decimal("1734.58"),
                    ordem=4,
                ),
                # (i) Informações Adicionais (Bases de Cálculo)
                RubricaContrachequeCreate(
                    descricao="Base Cálculo do Teto",
                    natureza=NaturezaRubrica.INFO_ADICIONAL,
                    valor=Decimal("0.00"),
                    ordem=1,
                ),
                RubricaContrachequeCreate(
                    descricao="Base Cálculo do I.R.",
                    natureza=NaturezaRubrica.INFO_ADICIONAL,
                    valor=Decimal("9612.07"),
                    ordem=2,
                ),
                RubricaContrachequeCreate(
                    descricao="Depósito FGTS",
                    natureza=NaturezaRubrica.INFO_ADICIONAL,
                    valor=Decimal("848.01"),
                    ordem=3,
                ),
                RubricaContrachequeCreate(
                    descricao="Consignação facultativa exclusivo cartão de crédito",
                    natureza=NaturezaRubrica.INFO_ADICIONAL,
                    valor=Decimal("530.00"),
                    ordem=4,
                ),
                RubricaContrachequeCreate(
                    descricao="Margem Consignável 30%",
                    natureza=NaturezaRubrica.INFO_ADICIONAL,
                    valor=Decimal("2195.64"),
                    ordem=5,
                ),
            ]
            for rub in rubricas_sougov:
                await facade.criar_rubrica_contracheque(rub)

        await facade.service.sincronizar_salario_contracheque()

        res_cart = await session.execute(select(CartaoCredito))
        if res_cart.scalars().first() is None:
            await facade.criar_cartao(
                CartaoCreditoCreate(
                    nome="Nubank Ultravioleta",
                    limite_total=Decimal("18000.00"),
                    dia_fechamento=3,
                    dia_vencimento=10,
                )
            )
            await facade.criar_cartao(
                CartaoCreditoCreate(
                    nome="Itaú Personnalité Black",
                    limite_total=Decimal("25000.00"),
                    dia_fechamento=18,
                    dia_vencimento=25,
                )
            )

        res_emp = await session.execute(select(Emprestimo))
        if res_emp.scalars().first() is None:
            session.add(
                Emprestimo(
                    descricao="Financiamento Imobiliário",
                    instituicao="Caixa Econômica",
                    saldo_devedor_inicial=Decimal("100000.00"),
                    saldo_devedor_atual=Decimal("87158.42"),
                    taxa_juros_mensal=Decimal("0.010000"),
                    prazo_total=120,
                    parcelas_pagas=24,
                    valor_parcela=Decimal("1434.71"),
                    dia_vencimento=15,
                    data_contratacao=date(ano - 2, mes, 15),
                )
            )
            await session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for col_sql in (
            "ALTER TABLE emprestimos ADD COLUMN instituicao VARCHAR(80) NOT NULL DEFAULT 'Banco / Financiadora'",
            "ALTER TABLE emprestimos ADD COLUMN dia_vencimento INTEGER NOT NULL DEFAULT 10",
            "ALTER TABLE emprestimos ADD COLUMN descontado_em_folha BOOLEAN NOT NULL DEFAULT 0",
            "ALTER TABLE transacoes ADD COLUMN parcela_atual INTEGER",
            "ALTER TABLE transacoes ADD COLUMN total_parcelas INTEGER",
            "ALTER TABLE transacoes ADD COLUMN grupo_parcelamento VARCHAR(64)",
            "ALTER TABLE transacoes ADD COLUMN origem_recorrente_id INTEGER REFERENCES lancamentos_recorrentes(id) ON DELETE CASCADE",
            "ALTER TABLE transacoes ADD COLUMN origem_emprestimo_id INTEGER REFERENCES emprestimos(id) ON DELETE CASCADE",
        ):
            try:
                await conn.execute(text(col_sql))
            except Exception:
                pass

        # Garante que empréstimos consignados fiquem marcados como descontados em folha e sem duplicidade no extrato mensal
        await conn.execute(
            text(
                "UPDATE emprestimos SET descontado_em_folha = 1 WHERE lower(descricao) LIKE '%consignado%'"
            )
        )
        await conn.execute(
            text(
                "DELETE FROM transacoes WHERE origem_emprestimo_id IN (SELECT id FROM emprestimos WHERE descontado_em_folha = 1 OR lower(descricao) LIKE '%consignado%')"
            )
        )
    await seed_dados_iniciais()
    yield
    await engine.dispose()


app = FastAPI(
    title="Prumo — Gestão Financeira (Caixa, Crédito & Patrimônio) API",
    version="2.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(financeiro.router, prefix="/api/v1")
app.include_router(emprestimos.router, prefix="/api/v1")
