from decimal import Decimal, ROUND_HALF_UP
import math
from fastapi import HTTPException, status

from app.models.emprestimo import Emprestimo
from app.repositories.financeiro_repositories import EmprestimoRepository
from app.schemas.emprestimo import EmprestimoCreate, SimulacaoAmortizacaoResponse

CENTAVO = Decimal("0.01")


class EmprestimoService:
    """
    Camada de Serviço (Regras de Negócio e Cálculos Matemáticos).
    Suporta empréstimos novos e em andamento (`parcelas_pagas > 0`), calculando
    automaticamente a parcela Price, a evolução do saldo devedor até a parcela atual
    e a simulação de amortização extraordinária a partir do momento atual.
    """

    def __init__(self, repository: EmprestimoRepository) -> None:
        self.repository = repository

    @staticmethod
    def calcular_parcela_price(
        saldo_inicial: Decimal, taxa_mensal: Decimal, prazo_total: int
    ) -> Decimal:
        """
        Calcula a prestação fixa mensal (PMT) pela fórmula da Tabela Price:
        PMT = PV * [i * (1 + i)^n] / [(1 + i)^n - 1]
        """
        pv = float(saldo_inicial)
        i = float(taxa_mensal)
        n = int(prazo_total)
        if i <= 0:
            return (saldo_inicial / Decimal(n)).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        fator = math.pow(1.0 + i, n)
        pmt = pv * (i * fator) / (fator - 1.0)
        return Decimal(str(pmt)).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @staticmethod
    def calcular_saldo_apos_parcelas_pagas(
        saldo_inicial: Decimal,
        taxa_mensal: Decimal,
        valor_parcela: Decimal,
        parcelas_pagas: int,
    ) -> Decimal:
        """
        Evolui o saldo devedor desde o início do contrato até a quantidade de `parcelas_pagas`
        para determinar o saldo devedor exato no momento atual de um empréstimo em andamento.
        """
        if parcelas_pagas <= 0:
            return saldo_inicial.quantize(CENTAVO, rounding=ROUND_HALF_UP)

        saldo = saldo_inicial.quantize(CENTAVO, rounding=ROUND_HALF_UP)
        for _ in range(parcelas_pagas):
            if saldo <= Decimal("0.00"):
                break
            juros_mes = (saldo * taxa_mensal).quantize(CENTAVO, rounding=ROUND_HALF_UP)
            amortizacao = valor_parcela - juros_mes
            if amortizacao <= Decimal("0.00"):
                break
            saldo = max(Decimal("0.00"), (saldo - amortizacao).quantize(CENTAVO))
        return saldo

    @staticmethod
    def _projetar_cronograma_price(
        saldo_devedor: Decimal,
        taxa_mensal: Decimal,
        valor_parcela: Decimal,
    ) -> tuple[int, Decimal]:
        """
        Projeta a evolução do saldo devedor na Tabela Price mantendo o valor da parcela fixo.
        Retorna:
          - quantidade de parcelas necessárias para quitar o saldo
          - somatório exato de juros pagos até a quitação
        """
        if saldo_devedor <= Decimal("0.00"):
            return 0, Decimal("0.00")

        juros_primeiro_mes = (saldo_devedor * taxa_mensal).quantize(
            CENTAVO, rounding=ROUND_HALF_UP
        )
        if valor_parcela <= juros_primeiro_mes:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "O valor da parcela é insuficiente para cobrir os juros mensais "
                    "do saldo devedor atual (amortização negativa)."
                ),
            )

        saldo = saldo_devedor
        total_juros = Decimal("0.00")
        parcelas = 0

        while saldo > Decimal("0.00"):
            parcelas += 1
            juros_mes = (saldo * taxa_mensal).quantize(CENTAVO, rounding=ROUND_HALF_UP)
            total_juros += juros_mes

            amortizacao_principal = valor_parcela - juros_mes
            if amortizacao_principal >= saldo:
                saldo = Decimal("0.00")
            else:
                saldo -= amortizacao_principal

        return parcelas, total_juros.quantize(CENTAVO, rounding=ROUND_HALF_UP)

    async def criar_emprestimo_inteligente(
        self, payload: EmprestimoCreate
    ) -> Emprestimo:
        """
        Cria um empréstimo novo ou em andamento:
        - Se `valor_parcela` não for enviado, calcula automaticamente pela Tabela Price.
        - Se `parcelas_pagas > 0` e `saldo_devedor_atual` não for enviado (ou for igual ao inicial),
          calcula automaticamente o saldo devedor atual após as parcelas já pagas.
        """
        dados = payload.model_dump()
        saldo_inicial = Decimal(dados["saldo_devedor_inicial"]).quantize(CENTAVO)
        taxa_mensal = Decimal(dados["taxa_juros_mensal"])
        prazo_total = int(dados["prazo_total"])
        parcelas_pagas = int(dados.get("parcelas_pagas") or 0)

        valor_parcela = dados.get("valor_parcela")
        if valor_parcela is None or Decimal(valor_parcela) <= Decimal("0.00"):
            valor_parcela = self.calcular_parcela_price(
                saldo_inicial=saldo_inicial,
                taxa_mensal=taxa_mensal,
                prazo_total=prazo_total,
            )
            dados["valor_parcela"] = valor_parcela
        else:
            valor_parcela = Decimal(valor_parcela).quantize(CENTAVO)

        saldo_atual_informado = dados.get("saldo_devedor_atual")
        if (
            saldo_atual_informado is None
            or Decimal(saldo_atual_informado) <= Decimal("0.00")
            or (
                parcelas_pagas > 0
                and Decimal(saldo_atual_informado).quantize(CENTAVO) == saldo_inicial
            )
        ):
            dados["saldo_devedor_atual"] = self.calcular_saldo_apos_parcelas_pagas(
                saldo_inicial=saldo_inicial,
                taxa_mensal=taxa_mensal,
                valor_parcela=valor_parcela,
                parcelas_pagas=parcelas_pagas,
            )

        if "consignado" in str(dados.get("descricao", "")).lower():
            dados["descontado_em_folha"] = True

        db_obj = Emprestimo(**dados)
        self.repository.session.add(db_obj)
        await self.repository.session.commit()
        await self.repository.session.refresh(db_obj)
        return db_obj

    async def registrar_pagamento_parcela(self, emprestimo_id: int) -> Emprestimo:
        """
        Avança 1 parcela no contrato em andamento, abatendo a amortização mensal
        (Parcela - Juros do Mês) do saldo devedor atual.
        """
        emprestimo = await self.repository.get_by_id(emprestimo_id)
        if not emprestimo:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Empréstimo não encontrado.",
            )
        if emprestimo.parcelas_pagas >= emprestimo.prazo_total or emprestimo.saldo_devedor_atual <= Decimal("0.00"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Todas as parcelas deste empréstimo já foram pagas.",
            )

        saldo = Decimal(emprestimo.saldo_devedor_atual).quantize(CENTAVO)
        taxa = Decimal(emprestimo.taxa_juros_mensal)
        parcela = Decimal(emprestimo.valor_parcela).quantize(CENTAVO)

        juros_mes = (saldo * taxa).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        amortizacao = max(Decimal("0.00"), parcela - juros_mes)

        emprestimo.saldo_devedor_atual = max(
            Decimal("0.00"), (saldo - amortizacao).quantize(CENTAVO)
        )
        emprestimo.parcelas_pagas += 1

        self.repository.session.add(emprestimo)
        await self.repository.session.commit()
        await self.repository.session.refresh(emprestimo)
        return emprestimo

    async def simular_amortizacao(
        self, emprestimo_id: int, valor_aporte: Decimal
    ) -> SimulacaoAmortizacaoResponse:
        """
        Simula o impacto de um aporte extraordinário abatendo 100% do saldo devedor principal
        a partir do momento atual do contrato (`saldo_devedor_atual` e `parcelas_pagas`).
        """
        if valor_aporte <= Decimal("0.00"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O valor do aporte deve ser estritamente maior que zero.",
            )

        emprestimo: Emprestimo | None = await self.repository.get_by_id(emprestimo_id)
        if not emprestimo:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Empréstimo com ID {emprestimo_id} não encontrado.",
            )

        saldo_atual = Decimal(emprestimo.saldo_devedor_atual).quantize(CENTAVO)
        taxa_mensal = Decimal(emprestimo.taxa_juros_mensal)
        valor_parcela = Decimal(emprestimo.valor_parcela).quantize(CENTAVO)

        if saldo_atual <= Decimal("0.00"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Este empréstimo já se encontra integralmente quitado.",
            )

        # 1. Cenário Atual (a partir da parcela em andamento, sem aporte extra)
        parcelas_antes, juros_totais_antes = self._projetar_cronograma_price(
            saldo_devedor=saldo_atual,
            taxa_mensal=taxa_mensal,
            valor_parcela=valor_parcela,
        )

        # 2. Abatimento de 100% do aporte diretamente no Saldo Devedor Principal Atual
        aporte_efetivo = min(valor_aporte.quantize(CENTAVO), saldo_atual)
        novo_saldo = (saldo_atual - aporte_efetivo).quantize(
            CENTAVO, rounding=ROUND_HALF_UP
        )

        # 3. Cenário Pós-Aporte (com redução de prazo mantendo a parcela fixa)
        parcelas_depois, juros_totais_depois = self._projetar_cronograma_price(
            saldo_devedor=novo_saldo,
            taxa_mensal=taxa_mensal,
            valor_parcela=valor_parcela,
        )

        # (a) Quantas parcelas finais foram eliminadas a partir do momento atual
        parcelas_eliminadas = max(0, parcelas_antes - parcelas_depois)

        # (b) Valor exato de juros economizados
        juros_economizados = (juros_totais_antes - juros_totais_depois).quantize(
            CENTAVO, rounding=ROUND_HALF_UP
        )

        return SimulacaoAmortizacaoResponse(
            emprestimo_id=emprestimo.id,
            valor_aporte=aporte_efetivo,
            parcelas_ja_pagas=emprestimo.parcelas_pagas,
            parcela_atual_numero=emprestimo.parcela_atual_numero,
            saldo_devedor_anterior=saldo_atual,
            novo_saldo_devedor=novo_saldo,
            parcelas_restantes_antes=parcelas_antes,
            parcelas_restantes_depois=parcelas_depois,
            parcelas_eliminadas=parcelas_eliminadas,
            juros_economizados=juros_economizados,
            quitado_integralmente=(novo_saldo == Decimal("0.00")),
        )
