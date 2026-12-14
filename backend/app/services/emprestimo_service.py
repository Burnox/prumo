import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Optional

from fastapi import HTTPException, status

from app.models.emprestimo import Emprestimo
from app.repositories.financeiro_repositories import EmprestimoRepository
from app.schemas.emprestimo import (
    EfetivarAmortizacaoRequest,
    EmprestimoCreate,
    EmprestimoUpdate,
    ParcelaAntecipacaoItem,
    SimulacaoAmortizacaoRequest,
    SimulacaoAmortizacaoResponse,
)

CENTAVO = Decimal("0.01")
TAXA_QUANT = Decimal("0.000001")
TOLERANCIA_RESIDUO = Decimal("0.50")


def _adicionar_meses(
    data_base: date, meses_offset: int, dia_fixo: Optional[int] = None
) -> date:
    mes_zero = (data_base.month - 1) + meses_offset
    novo_ano = data_base.year + (mes_zero // 12)
    novo_mes = (mes_zero % 12) + 1
    ultimo_dia = calendar.monthrange(novo_ano, novo_mes)[1]
    dia_alvo = dia_fixo if dia_fixo is not None else data_base.day
    return date(novo_ano, novo_mes, min(max(1, dia_alvo), ultimo_dia))


class EmprestimoService:
    """
    Camada de Serviço (Regras de Negócio e Cálculos Matemáticos — Tabela Price / BACEN).
    - Separa Valor Liberado (líquido recebido) de Valor Total do Empréstimo (base p/ Price e CET).
    - Calcula Valor Presente exato do saldo devedor e amortizações pela taxa contratual mensal
      (Art. 52 §2º do CDC e Resoluções CMN 3.516/2007 e 4.320/2014).
    - Calcula CET mensal (TIR) e CET anual (base 365 dias corridos — Res. CMN 3.517/4.881).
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
        if prazo_total <= 0:
            return Decimal("0.00")
        pv = float(saldo_inicial)
        i = float(taxa_mensal)
        n = int(prazo_total)
        if i <= 0:
            return (saldo_inicial / Decimal(n)).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        fator = math.pow(1.0 + i, n)
        pmt = pv * (i * fator) / (fator - 1.0)
        return Decimal(str(pmt)).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @staticmethod
    def calcular_valor_presente_parcelas(
        valor_parcela: Decimal, taxa_mensal: Decimal, parcelas_restantes: int
    ) -> Decimal:
        """
        Calcula o Valor Presente exato (Saldo Devedor para quitação/amortização hoje)
        de `parcelas_restantes` prestações iguais descontadas à taxa contratual mensal:
        VP = PMT * [1 - (1 + i)^(-n_rest)] / i
        """
        if parcelas_restantes <= 0:
            return Decimal("0.00")
        pmt = float(valor_parcela)
        i = float(taxa_mensal)
        if i <= 0:
            return (valor_parcela * Decimal(parcelas_restantes)).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
        vp = pmt * (1.0 - math.pow(1.0 + i, -parcelas_restantes)) / i
        return Decimal(str(vp)).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @staticmethod
    def calcular_taxa_anual_equivalente(taxa_mensal: Decimal) -> Decimal:
        """Converte taxa mensal composta em taxa anual equivalente: (1 + i)^12 - 1."""
        i = float(taxa_mensal)
        if i <= 0:
            return Decimal("0.000000")
        anual = math.pow(1.0 + i, 12) - 1.0
        return Decimal(str(anual)).quantize(TAXA_QUANT, rounding=ROUND_HALF_UP)

    @staticmethod
    def calcular_cet_mensal_irr(
        valor_liberado: Decimal, valor_parcela: Decimal, prazo_total: int
    ) -> Decimal:
        """
        Encontra a taxa mensal (TIR) que iguala o Valor Liberado líquido
        ao fluxo das `prazo_total` parcelas de `valor_parcela`.
        """
        pv = float(valor_liberado)
        pmt = float(valor_parcela)
        n = int(prazo_total)
        if pv <= 0 or pmt <= 0 or n <= 0 or (pmt * n) <= pv:
            return Decimal("0.000000")

        lo, hi = 0.000001, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2.0
            npv = pmt * (1.0 - math.pow(1.0 + mid, -n)) / mid
            if npv > pv:
                lo = mid
            else:
                hi = mid
        return Decimal(str((lo + hi) / 2.0)).quantize(TAXA_QUANT, rounding=ROUND_HALF_UP)

    @staticmethod
    def calcular_cet_anual_bacen(
        valor_liberado: Decimal,
        valor_parcela: Decimal,
        prazo_total: int,
        data_contratacao: date,
        data_primeira_parcela: date,
    ) -> Decimal:
        """
        Calcula o CET Anual na convenção oficial do Banco Central (base 365 dias corridos):
        Valor_Liberado = sum(PMT / (1 + CET_aa)^((d_k - data_contratacao).days / 365))
        """
        pv = float(valor_liberado)
        pmt = float(valor_parcela)
        n = int(prazo_total)
        if pv <= 0 or pmt <= 0 or n <= 0 or (pmt * n) <= pv:
            return Decimal("0.000000")

        primeira = data_primeira_parcela
        if primeira <= data_contratacao:
            primeira = _adicionar_meses(data_contratacao, 1, dia_fixo=data_primeira_parcela.day)

        expoentes = [
            max(
                1.0 / 365.0,
                (_adicionar_meses(primeira, k, dia_fixo=primeira.day) - data_contratacao).days
                / 365.0,
            )
            for k in range(n)
        ]

        lo, hi = 0.000001, 20.0
        for _ in range(100):
            mid = (lo + hi) / 2.0
            base = 1.0 + mid
            npv = sum(pmt / math.pow(base, exp) for exp in expoentes)
            if npv > pv:
                lo = mid
            else:
                hi = mid
        return Decimal(str((lo + hi) / 2.0)).quantize(TAXA_QUANT, rounding=ROUND_HALF_UP)

    @staticmethod
    def estimar_data_proxima_parcela(
        data_contratacao: date,
        parcelas_pagas: int,
        prazo_total: int,
        dia_vencimento: int,
    ) -> Optional[date]:
        if parcelas_pagas >= prazo_total:
            return None
        return _adicionar_meses(
            data_contratacao, parcelas_pagas + 1, dia_fixo=dia_vencimento
        )

    @staticmethod
    def calcular_saldo_apos_parcelas_pagas(
        saldo_inicial: Decimal,
        taxa_mensal: Decimal,
        valor_parcela: Decimal,
        parcelas_pagas: int,
        prazo_total: Optional[int] = None,
    ) -> Decimal:
        """
        Determina o saldo devedor atual após `parcelas_pagas` prestações.
        Quando `prazo_total` é conhecido, usa o Valor Presente exato das parcelas restantes,
        garantindo consistência com o valor de quitação do banco e eliminando deriva de centavos.
        """
        if parcelas_pagas <= 0:
            return saldo_inicial.quantize(CENTAVO, rounding=ROUND_HALF_UP)

        if prazo_total is not None and prazo_total > 0:
            restantes = max(prazo_total - parcelas_pagas, 0)
            if restantes == 0:
                return Decimal("0.00")
            return EmprestimoService.calcular_valor_presente_parcelas(
                valor_parcela=valor_parcela,
                taxa_mensal=taxa_mensal,
                parcelas_restantes=restantes,
            )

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
    ) -> tuple[int, int, Decimal, Decimal, Decimal, list[Decimal]]:
        """
        Projeta a evolução do saldo devedor na Tabela Price mantendo a parcela fixa.
        Absorve resíduos sub-centavo (<= R$ 0,50) na última parcela cheia para não criar
        parcelas fantasmas por arredondamento.
        Retorna:
          - total_parcelas (int)
          - parcelas_cheias (int)
          - valor_ultima_parcela_residual (Decimal; 0.00 quando todas são cheias)
          - total_pago (Decimal)
          - total_juros (Decimal)
          - lista de prestações projetadas (list[Decimal])
        """
        saldo = saldo_devedor.quantize(CENTAVO, rounding=ROUND_HALF_UP)
        if saldo <= Decimal("0.00"):
            return 0, 0, Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), []

        parcela = valor_parcela.quantize(CENTAVO, rounding=ROUND_HALF_UP)
        juros_primeiro_mes = (saldo * taxa_mensal).quantize(
            CENTAVO, rounding=ROUND_HALF_UP
        )
        if parcela <= juros_primeiro_mes:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "O valor da parcela é insuficiente para cobrir os juros mensais "
                    "do saldo devedor atual (amortização negativa)."
                ),
            )

        total_juros = Decimal("0.00")
        total_pago = Decimal("0.00")
        parcelas_cheias = 0
        tem_residual = False
        prestacoes: list[Decimal] = []

        while saldo > Decimal("0.00"):
            if len(prestacoes) >= 1200:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Cronograma excedeu o limite máximo de 1200 parcelas.",
                )
            juros_mes = (saldo * taxa_mensal).quantize(CENTAVO, rounding=ROUND_HALF_UP)
            amort = parcela - juros_mes
            if amort >= saldo:
                if saldo <= TOLERANCIA_RESIDUO and parcelas_cheias > 0:
                    total_pago += saldo
                    prestacoes[-1] = (prestacoes[-1] + saldo).quantize(
                        CENTAVO, rounding=ROUND_HALF_UP
                    )
                    saldo = Decimal("0.00")
                    break
                pagamento_final = (saldo + juros_mes).quantize(
                    CENTAVO, rounding=ROUND_HALF_UP
                )
                total_juros += juros_mes
                total_pago += pagamento_final
                prestacoes.append(pagamento_final)
                if abs(pagamento_final - parcela) <= TOLERANCIA_RESIDUO:
                    parcelas_cheias += 1
                else:
                    tem_residual = True
                saldo = Decimal("0.00")
                break

            total_juros += juros_mes
            total_pago += parcela
            prestacoes.append(parcela)
            saldo = (saldo - amort).quantize(CENTAVO, rounding=ROUND_HALF_UP)
            parcelas_cheias += 1

        valor_residual = prestacoes[-1] if tem_residual else Decimal("0.00")
        return (
            len(prestacoes),
            parcelas_cheias,
            valor_residual.quantize(CENTAVO, rounding=ROUND_HALF_UP),
            total_pago.quantize(CENTAVO, rounding=ROUND_HALF_UP),
            total_juros.quantize(CENTAVO, rounding=ROUND_HALF_UP),
            prestacoes,
        )

    def _preencher_taxas_e_datas_contrato(
        self,
        *,
        valor_liberado: Optional[Decimal],
        saldo_inicial: Decimal,
        taxa_mensal: Decimal,
        taxa_anual: Optional[Decimal],
        cet_mensal: Optional[Decimal],
        cet_anual: Optional[Decimal],
        valor_parcela: Decimal,
        prazo_total: int,
        parcelas_pagas: int,
        dia_vencimento: int,
        data_contratacao: date,
        data_proxima_parcela: Optional[date],
    ) -> dict:
        v_lib = (
            Decimal(valor_liberado).quantize(CENTAVO)
            if valor_liberado is not None
            else saldo_inicial
        )
        dia_efetivo = data_proxima_parcela.day if data_proxima_parcela else dia_vencimento
        prox_parcela = data_proxima_parcela or self.estimar_data_proxima_parcela(
            data_contratacao=data_contratacao,
            parcelas_pagas=parcelas_pagas,
            prazo_total=prazo_total,
            dia_vencimento=dia_efetivo,
        )

        if prox_parcela is not None:
            data_primeira = _adicionar_meses(
                prox_parcela, -parcelas_pagas, dia_fixo=prox_parcela.day
            )
        else:
            data_primeira = _adicionar_meses(
                data_contratacao, 1, dia_fixo=dia_efetivo
            )

        taxa_aa = (
            Decimal(taxa_anual).quantize(TAXA_QUANT)
            if taxa_anual is not None
            else self.calcular_taxa_anual_equivalente(taxa_mensal)
        )

        if cet_mensal is not None:
            cet_am = Decimal(cet_mensal).quantize(TAXA_QUANT)
        elif v_lib < saldo_inicial:
            cet_am = self.calcular_cet_mensal_irr(v_lib, valor_parcela, prazo_total)
        else:
            cet_am = taxa_mensal.quantize(TAXA_QUANT)

        if cet_anual is not None:
            cet_aa = Decimal(cet_anual).quantize(TAXA_QUANT)
        elif v_lib < saldo_inicial:
            cet_aa = self.calcular_cet_anual_bacen(
                valor_liberado=v_lib,
                valor_parcela=valor_parcela,
                prazo_total=prazo_total,
                data_contratacao=data_contratacao,
                data_primeira_parcela=data_primeira,
            )
        else:
            cet_aa = self.calcular_taxa_anual_equivalente(cet_am)

        return {
            "valor_liberado": v_lib,
            "taxa_juros_anual": taxa_aa,
            "cet_mensal": cet_am,
            "cet_anual": cet_aa,
            "dia_vencimento": dia_efetivo,
            "data_proxima_parcela": prox_parcela,
        }

    async def criar_emprestimo_inteligente(
        self, payload: EmprestimoCreate
    ) -> Emprestimo:
        """
        Cria um empréstimo novo ou em andamento:
        - Calcula automaticamente `valor_parcela` pela Tabela Price sobre `saldo_devedor_inicial`
          (Valor Total do Empréstimo / Base p/ CET) caso omitido.
        - Calcula `saldo_devedor_atual` pelo Valor Presente exato das parcelas restantes se omitido.
        - Preenche `valor_liberado`, `taxa_juros_anual`, `cet_mensal`, `cet_anual` e `data_proxima_parcela`.
        """
        dados = payload.model_dump()
        taxa_mensal = Decimal(dados["taxa_juros_mensal"])
        prazo_total = int(dados["prazo_total"])
        parcelas_pagas = int(dados.get("parcelas_pagas") or 0)

        saldo_inicial_raw = dados.get("saldo_devedor_inicial")
        valor_parcela_raw = dados.get("valor_parcela")

        if saldo_inicial_raw is None or Decimal(saldo_inicial_raw) <= Decimal("0.00"):
            if valor_parcela_raw is None or Decimal(valor_parcela_raw) <= Decimal("0.00"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Informe o Valor da Parcela ou o Valor Total do Empréstimo para calcular o contrato.",
                )
            valor_parcela = Decimal(valor_parcela_raw).quantize(CENTAVO)
            saldo_inicial = self.calcular_valor_presente_parcelas(
                valor_parcela=valor_parcela,
                taxa_mensal=taxa_mensal,
                parcelas_restantes=prazo_total,
            )
            if (
                dados.get("valor_liberado") is not None
                and Decimal(dados["valor_liberado"]).quantize(CENTAVO) > saldo_inicial
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="O Valor Liberado informado é maior que o Valor Total Financiado calculado pelas parcelas e taxa de juros.",
                )
            dados["saldo_devedor_inicial"] = saldo_inicial
            dados["valor_parcela"] = valor_parcela
        else:
            saldo_inicial = Decimal(saldo_inicial_raw).quantize(CENTAVO)
            dados["saldo_devedor_inicial"] = saldo_inicial
            if valor_parcela_raw is None or Decimal(valor_parcela_raw) <= Decimal("0.00"):
                valor_parcela = self.calcular_parcela_price(
                    saldo_inicial=saldo_inicial,
                    taxa_mensal=taxa_mensal,
                    prazo_total=prazo_total,
                )
                dados["valor_parcela"] = valor_parcela
            else:
                valor_parcela = Decimal(valor_parcela_raw).quantize(CENTAVO)
                dados["valor_parcela"] = valor_parcela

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
                prazo_total=prazo_total,
            )

        extras = self._preencher_taxas_e_datas_contrato(
            valor_liberado=dados.get("valor_liberado"),
            saldo_inicial=saldo_inicial,
            taxa_mensal=taxa_mensal,
            taxa_anual=dados.get("taxa_juros_anual"),
            cet_mensal=dados.get("cet_mensal"),
            cet_anual=dados.get("cet_anual"),
            valor_parcela=valor_parcela,
            prazo_total=prazo_total,
            parcelas_pagas=parcelas_pagas,
            dia_vencimento=int(dados.get("dia_vencimento") or 10),
            data_contratacao=dados["data_contratacao"],
            data_proxima_parcela=dados.get("data_proxima_parcela"),
        )
        dados.update(extras)

        if "consignado" in str(dados.get("descricao", "")).lower():
            dados["descontado_em_folha"] = True

        db_obj = Emprestimo(**dados)
        self.repository.session.add(db_obj)
        await self.repository.session.commit()
        await self.repository.session.refresh(db_obj)
        return db_obj

    async def atualizar_emprestimo_inteligente(
        self, emprestimo_id: int, payload: EmprestimoUpdate
    ) -> Emprestimo:
        db_obj = await self.repository.get_by_id(emprestimo_id)
        if not db_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Empréstimo não encontrado.",
            )

        dados = payload.model_dump(exclude_unset=True)
        recalcular_auto = bool(dados.pop("recalcular_automaticamente", False))

        prazo_total = int(dados.get("prazo_total", db_obj.prazo_total))
        parcelas_pagas = int(dados.get("parcelas_pagas", db_obj.parcelas_pagas))
        if parcelas_pagas > prazo_total:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="O número de parcelas pagas não pode ser maior que o prazo total.",
            )

        taxa_mensal = Decimal(dados.get("taxa_juros_mensal", db_obj.taxa_juros_mensal))
        cet_mensal_val = (
            dados["cet_mensal"] if "cet_mensal" in dados else db_obj.cet_mensal
        )
        if cet_mensal_val is not None and Decimal(cet_mensal_val) < taxa_mensal:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="O CET mensal não pode ser menor que a taxa de juros mensal contratual.",
            )

        valor_parcela_raw = (
            dados["valor_parcela"]
            if "valor_parcela" in dados
            else db_obj.valor_parcela
        )
        saldo_inicial_in_dados = dados.get("saldo_devedor_inicial")
        if "saldo_devedor_inicial" in dados and (
            saldo_inicial_in_dados is None or Decimal(saldo_inicial_in_dados) <= Decimal("0.00")
        ):
            if valor_parcela_raw is None or Decimal(valor_parcela_raw) <= Decimal("0.00"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Informe o Valor da Parcela ou o Valor Total do Empréstimo para calcular o contrato.",
                )
            valor_parcela = Decimal(valor_parcela_raw).quantize(CENTAVO)
            saldo_inicial = self.calcular_valor_presente_parcelas(
                valor_parcela=valor_parcela,
                taxa_mensal=taxa_mensal,
                parcelas_restantes=prazo_total,
            )
            dados["saldo_devedor_inicial"] = saldo_inicial
            dados["valor_parcela"] = valor_parcela
        else:
            saldo_inicial = Decimal(
                saldo_inicial_in_dados if saldo_inicial_in_dados is not None else db_obj.saldo_devedor_inicial
            ).quantize(CENTAVO)
            if recalcular_auto or valor_parcela_raw is None or Decimal(valor_parcela_raw) <= Decimal("0.00"):
                if "valor_parcela" not in dados or dados.get("valor_parcela") is None:
                    valor_parcela = self.calcular_parcela_price(
                        saldo_inicial=saldo_inicial,
                        taxa_mensal=taxa_mensal,
                        prazo_total=prazo_total,
                    )
                    dados["valor_parcela"] = valor_parcela
                else:
                    valor_parcela = Decimal(dados["valor_parcela"]).quantize(CENTAVO)
            else:
                valor_parcela = Decimal(valor_parcela_raw).quantize(CENTAVO)

        valor_liberado_raw = (
            dados["valor_liberado"]
            if "valor_liberado" in dados
            else db_obj.valor_liberado
        )
        if valor_liberado_raw is not None:
            v_lib = Decimal(valor_liberado_raw).quantize(CENTAVO)
            if v_lib > saldo_inicial:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="O Valor Total do Empréstimo não pode ser menor que o Valor Liberado líquido.",
                )
        else:
            v_lib = saldo_inicial

        if recalcular_auto or ("saldo_devedor_atual" in dados and dados["saldo_devedor_atual"] is None):
            if "saldo_devedor_atual" not in dados or dados["saldo_devedor_atual"] is None:
                dados["saldo_devedor_atual"] = self.calcular_saldo_apos_parcelas_pagas(
                    saldo_inicial=saldo_inicial,
                    taxa_mensal=taxa_mensal,
                    valor_parcela=valor_parcela,
                    parcelas_pagas=parcelas_pagas,
                    prazo_total=prazo_total,
                )

        if "taxa_juros_mensal" in dados and "taxa_juros_anual" not in dados:
            dados["taxa_juros_anual"] = self.calcular_taxa_anual_equivalente(taxa_mensal)
        if "cet_mensal" in dados and "cet_anual" not in dados and dados["cet_mensal"] is not None:
            dados["cet_anual"] = self.calcular_taxa_anual_equivalente(
                Decimal(dados["cet_mensal"])
            )

        if (
            "data_proxima_parcela" in dados
            and dados["data_proxima_parcela"] is not None
            and "dia_vencimento" not in dados
        ):
            dados["dia_vencimento"] = dados["data_proxima_parcela"].day

        for campo, valor in dados.items():
            setattr(db_obj, campo, valor)

        # Garante preenchimento caso campos novos ainda estivessem nulos no registro antigo
        extras = self._preencher_taxas_e_datas_contrato(
            valor_liberado=db_obj.valor_liberado if db_obj.valor_liberado is not None else v_lib,
            saldo_inicial=Decimal(db_obj.saldo_devedor_inicial).quantize(CENTAVO),
            taxa_mensal=Decimal(db_obj.taxa_juros_mensal),
            taxa_anual=db_obj.taxa_juros_anual,
            cet_mensal=db_obj.cet_mensal,
            cet_anual=db_obj.cet_anual,
            valor_parcela=Decimal(db_obj.valor_parcela).quantize(CENTAVO),
            prazo_total=db_obj.prazo_total,
            parcelas_pagas=db_obj.parcelas_pagas,
            dia_vencimento=db_obj.dia_vencimento,
            data_contratacao=db_obj.data_contratacao,
            data_proxima_parcela=db_obj.data_proxima_parcela,
        )
        if db_obj.valor_liberado is None:
            db_obj.valor_liberado = extras["valor_liberado"]
        if db_obj.taxa_juros_anual is None:
            db_obj.taxa_juros_anual = extras["taxa_juros_anual"]
        if db_obj.cet_mensal is None:
            db_obj.cet_mensal = extras["cet_mensal"]
        if db_obj.cet_anual is None:
            db_obj.cet_anual = extras["cet_anual"]
        if db_obj.data_proxima_parcela is None and db_obj.parcelas_pagas < db_obj.prazo_total:
            db_obj.data_proxima_parcela = extras["data_proxima_parcela"]

        self.repository.session.add(db_obj)
        await self.repository.session.commit()
        await self.repository.session.refresh(db_obj)
        return db_obj

    async def registrar_pagamento_parcela(self, emprestimo_id: int) -> Emprestimo:
        """
        Avança 1 parcela no contrato em andamento, abatendo a amortização mensal
        (Parcela - Juros do Mês) do saldo devedor atual e avançando `data_proxima_parcela`.
        """
        emprestimo = await self.repository.get_by_id(emprestimo_id)
        if not emprestimo:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Empréstimo não encontrado.",
            )
        if (
            emprestimo.parcelas_pagas >= emprestimo.prazo_total
            or Decimal(emprestimo.saldo_devedor_atual) <= Decimal("0.00")
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Todas as parcelas deste empréstimo já foram pagas.",
            )

        saldo = Decimal(emprestimo.saldo_devedor_atual).quantize(CENTAVO)
        taxa = Decimal(emprestimo.taxa_juros_mensal)
        parcela = Decimal(emprestimo.valor_parcela).quantize(CENTAVO)

        emprestimo.parcelas_pagas += 1
        if emprestimo.parcelas_pagas >= emprestimo.prazo_total:
            emprestimo.saldo_devedor_atual = Decimal("0.00")
            emprestimo.data_proxima_parcela = None
        else:
            juros_mes = (saldo * taxa).quantize(CENTAVO, rounding=ROUND_HALF_UP)
            amortizacao = max(Decimal("0.00"), parcela - juros_mes)
            novo_saldo = max(
                Decimal("0.00"), (saldo - amortizacao).quantize(CENTAVO)
            )
            if novo_saldo <= TOLERANCIA_RESIDUO:
                novo_saldo = Decimal("0.00")
            emprestimo.saldo_devedor_atual = novo_saldo

            if novo_saldo == Decimal("0.00"):
                emprestimo.data_proxima_parcela = None
            elif emprestimo.data_proxima_parcela is not None:
                emprestimo.data_proxima_parcela = _adicionar_meses(
                    emprestimo.data_proxima_parcela,
                    1,
                    dia_fixo=emprestimo.dia_vencimento,
                )
            else:
                emprestimo.data_proxima_parcela = self.estimar_data_proxima_parcela(
                    data_contratacao=emprestimo.data_contratacao,
                    parcelas_pagas=emprestimo.parcelas_pagas,
                    prazo_total=emprestimo.prazo_total,
                    dia_vencimento=emprestimo.dia_vencimento,
                )

        self.repository.session.add(emprestimo)
        await self.repository.session.commit()
        await self.repository.session.refresh(emprestimo)
        return emprestimo

    async def simular_amortizacao(
        self, emprestimo_id: int, payload: SimulacaoAmortizacaoRequest
    ) -> SimulacaoAmortizacaoResponse:
        """
        Simula o impacto de uma amortização extraordinária abatendo 100% do saldo devedor principal
        a partir do momento atual (`saldo_devedor_atual`), usando legalmente a taxa contratual mensal.
        Suporta entrada por `valor_aporte` (R$) ou `quantidade_parcelas_antecipar` (de trás pra frente),
        comparando Redução de Prazo vs. Redução da Parcela.
        """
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

        # 1. Cenário Atual sem aporte
        (
            parcelas_antes,
            _,
            _,
            _,
            juros_totais_antes,
            prestacoes,
        ) = self._projetar_cronograma_price(
            saldo_devedor=saldo_atual,
            taxa_mensal=taxa_mensal,
            valor_parcela=valor_parcela,
        )

        data_ref_proxima = emprestimo.data_proxima_parcela or self.estimar_data_proxima_parcela(
            data_contratacao=emprestimo.data_contratacao,
            parcelas_pagas=emprestimo.parcelas_pagas,
            prazo_total=emprestimo.prazo_total,
            dia_vencimento=emprestimo.dia_vencimento,
        )

        # 2. Tabela de desconto das últimas parcelas (de trás pra frente, a Valor Presente pela taxa contratual)
        ultimas_parcelas_vp: list[ParcelaAntecipacaoItem] = []
        acum_vp = Decimal("0.00")
        acum_nom = Decimal("0.00")
        taxa_f = float(taxa_mensal)
        n_prest = len(prestacoes)

        for idx_rev, m in enumerate(range(n_prest - 1, -1, -1), start=1):
            val_nom = (
                valor_parcela
                if abs(prestacoes[m] - valor_parcela) <= TOLERANCIA_RESIDUO
                else prestacoes[m]
            )
            meses_ate_venc = m + 1
            num_parcela = emprestimo.parcela_atual_numero + m
            dt_venc = (
                _adicionar_meses(data_ref_proxima, m, dia_fixo=emprestimo.dia_vencimento)
                if data_ref_proxima is not None
                else None
            )

            if idx_rev == n_prest:
                vp_hoje = max(
                    Decimal("0.00"),
                    (saldo_atual - acum_vp).quantize(CENTAVO, rounding=ROUND_HALF_UP),
                )
                acum_vp = saldo_atual
            else:
                if taxa_f <= 0:
                    vp_hoje = val_nom
                else:
                    vp_hoje = Decimal(
                        str(float(val_nom) / math.pow(1.0 + taxa_f, meses_ate_venc))
                    ).quantize(CENTAVO, rounding=ROUND_HALF_UP)
                acum_vp = min(
                    saldo_atual,
                    (acum_vp + vp_hoje).quantize(CENTAVO, rounding=ROUND_HALF_UP),
                )

            acum_nom += val_nom
            desconto_juros = max(
                Decimal("0.00"),
                (val_nom - vp_hoje).quantize(CENTAVO, rounding=ROUND_HALF_UP),
            )
            pct_desconto = (
                ((desconto_juros / val_nom) * Decimal("100.00")).quantize(
                    CENTAVO, rounding=ROUND_HALF_UP
                )
                if val_nom > Decimal("0.00")
                else Decimal("0.00")
            )
            econ_acum = max(
                Decimal("0.00"),
                (acum_nom - acum_vp).quantize(CENTAVO, rounding=ROUND_HALF_UP),
            )

            ultimas_parcelas_vp.append(
                ParcelaAntecipacaoItem(
                    qtd_parcelas_antecipadas=idx_rev,
                    numero_parcela=num_parcela,
                    meses_ate_vencimento=meses_ate_venc,
                    data_vencimento=dt_venc,
                    valor_nominal=val_nom,
                    valor_presente_hoje=vp_hoje,
                    desconto_juros=desconto_juros,
                    percentual_desconto=pct_desconto,
                    custo_acumulado_ate_aqui=acum_vp,
                    economia_acumulada_ate_aqui=econ_acum,
                )
            )

        # 3. Determina o valor do aporte efetivo
        if payload.valor_aporte is not None:
            aporte_bruto = payload.valor_aporte
        else:
            qtd = min(
                int(payload.quantidade_parcelas_antecipar or 1),
                len(ultimas_parcelas_vp),
            )
            aporte_bruto = (
                ultimas_parcelas_vp[qtd - 1].custo_acumulado_ate_aqui
                if qtd > 0
                else saldo_atual
            )

        if aporte_bruto <= Decimal("0.00"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O valor do aporte deve ser estritamente maior que zero.",
            )

        aporte_efetivo = min(aporte_bruto.quantize(CENTAVO), saldo_atual)
        novo_saldo = (saldo_atual - aporte_efetivo).quantize(
            CENTAVO, rounding=ROUND_HALF_UP
        )

        # 4. Cenário Pós-Aporte — Modalidade A: Redução de Prazo (mantendo parcela)
        (
            parcelas_depois_prazo,
            parcelas_cheias_depois,
            valor_residual,
            _,
            juros_depois_prazo,
            _,
        ) = self._projetar_cronograma_price(
            saldo_devedor=novo_saldo,
            taxa_mensal=taxa_mensal,
            valor_parcela=valor_parcela,
        )
        parcelas_eliminadas = max(0, parcelas_antes - parcelas_depois_prazo)
        juros_economizados_prazo = max(
            Decimal("0.00"),
            (juros_totais_antes - juros_depois_prazo).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            ),
        )

        # 5. Cenário Pós-Aporte — Modalidade B: Redução de Parcela (mantendo prazo)
        if novo_saldo <= Decimal("0.00"):
            nova_parcela_mantendo_prazo = Decimal("0.00")
            reducao_mensal_parcela = valor_parcela
            juros_economizados_parcela = juros_totais_antes
        else:
            nova_parcela_mantendo_prazo = self.calcular_parcela_price(
                saldo_inicial=novo_saldo,
                taxa_mensal=taxa_mensal,
                prazo_total=parcelas_antes,
            )
            reducao_mensal_parcela = max(
                Decimal("0.00"),
                (valor_parcela - nova_parcela_mantendo_prazo).quantize(
                    CENTAVO, rounding=ROUND_HALF_UP
                ),
            )
            _, _, _, _, juros_depois_parcela, _ = self._projetar_cronograma_price(
                saldo_devedor=novo_saldo,
                taxa_mensal=taxa_mensal,
                valor_parcela=nova_parcela_mantendo_prazo,
            )
            juros_economizados_parcela = max(
                Decimal("0.00"),
                (juros_totais_antes - juros_depois_parcela).quantize(
                    CENTAVO, rounding=ROUND_HALF_UP
                ),
            )

        # Sugestão exata para zerar parcela residual e fechar número inteiro de parcelas
        aporte_exato_inteira: Optional[Decimal] = None
        diferenca_inteira: Optional[Decimal] = None
        if (
            novo_saldo > Decimal("0.00")
            and valor_residual > Decimal("0.00")
            and parcelas_eliminadas < len(ultimas_parcelas_vp)
        ):
            custo_alvo = ultimas_parcelas_vp[parcelas_eliminadas].custo_acumulado_ate_aqui
            if custo_alvo > aporte_efetivo:
                aporte_exato_inteira = custo_alvo
                diferenca_inteira = (custo_alvo - aporte_efetivo).quantize(
                    CENTAVO, rounding=ROUND_HALF_UP
                )

        data_quitacao_original = (
            _adicionar_meses(
                data_ref_proxima,
                max(0, parcelas_antes - 1),
                dia_fixo=emprestimo.dia_vencimento,
            )
            if data_ref_proxima is not None and parcelas_antes > 0
            else None
        )

        if novo_saldo <= Decimal("0.00"):
            nova_data_quitacao: Optional[date] = date.today()
        elif payload.modalidade == "REDUZIR_PARCELA":
            nova_data_quitacao = data_quitacao_original
        elif data_ref_proxima is not None and parcelas_depois_prazo > 0:
            nova_data_quitacao = _adicionar_meses(
                data_ref_proxima,
                max(0, parcelas_depois_prazo - 1),
                dia_fixo=emprestimo.dia_vencimento,
            )
        else:
            nova_data_quitacao = None

        if payload.modalidade == "REDUZIR_PARCELA":
            parcelas_depois_resp = 0 if novo_saldo == Decimal("0.00") else parcelas_antes
            parcelas_cheias_resp = parcelas_depois_resp
            valor_residual_resp = Decimal("0.00")
            parcelas_eliminadas_resp = parcelas_antes if novo_saldo == Decimal("0.00") else 0
            juros_economizados_resp = juros_economizados_parcela
        else:
            parcelas_depois_resp = parcelas_depois_prazo
            parcelas_cheias_resp = parcelas_cheias_depois
            valor_residual_resp = valor_residual
            parcelas_eliminadas_resp = parcelas_eliminadas
            juros_economizados_resp = juros_economizados_prazo

        return SimulacaoAmortizacaoResponse(
            emprestimo_id=emprestimo.id,
            modalidade=payload.modalidade,
            valor_aporte=aporte_efetivo,
            parcelas_ja_pagas=emprestimo.parcelas_pagas,
            parcela_atual_numero=emprestimo.parcela_atual_numero,
            saldo_devedor_anterior=saldo_atual,
            novo_saldo_devedor=novo_saldo,
            taxa_juros_mensal_usada=taxa_mensal,
            valor_parcela_atual=valor_parcela,
            parcelas_restantes_antes=parcelas_antes,
            parcelas_restantes_depois=parcelas_depois_resp,
            parcelas_cheias_depois=parcelas_cheias_resp,
            valor_ultima_parcela_residual=valor_residual_resp,
            parcelas_eliminadas=parcelas_eliminadas_resp,
            juros_economizados=juros_economizados_resp,
            quitado_integralmente=(novo_saldo == Decimal("0.00")),
            aporte_exato_proxima_parcela_inteira=aporte_exato_inteira,
            diferenca_para_parcela_inteira=diferenca_inteira,
            nova_parcela_mantendo_prazo=nova_parcela_mantendo_prazo,
            reducao_mensal_parcela=reducao_mensal_parcela,
            juros_economizados_reduzindo_prazo=juros_economizados_prazo,
            juros_economizados_mantendo_prazo=juros_economizados_parcela,
            data_quitacao_original=data_quitacao_original,
            nova_data_quitacao=nova_data_quitacao,
            ultimas_parcelas_vp=ultimas_parcelas_vp,
        )

    async def efetivar_amortizacao(
        self, emprestimo_id: int, payload: EfetivarAmortizacaoRequest
    ) -> Emprestimo:
        """
        Aplica efetivamente uma amortização extraordinária no contrato salvo no banco.
        """
        simulacao = await self.simular_amortizacao(
            emprestimo_id=emprestimo_id,
            payload=SimulacaoAmortizacaoRequest(
                valor_aporte=payload.valor_aporte,
                modalidade=payload.modalidade,
            ),
        )
        emprestimo = await self.repository.get_by_id(emprestimo_id)
        assert emprestimo is not None

        emprestimo.saldo_devedor_atual = simulacao.novo_saldo_devedor
        if simulacao.novo_saldo_devedor <= Decimal("0.00"):
            emprestimo.saldo_devedor_atual = Decimal("0.00")
            emprestimo.prazo_total = emprestimo.parcelas_pagas
            emprestimo.data_proxima_parcela = None
        elif payload.modalidade == "REDUZIR_PRAZO":
            emprestimo.prazo_total = (
                emprestimo.parcelas_pagas + simulacao.parcelas_restantes_depois
            )
        else:
            emprestimo.valor_parcela = simulacao.nova_parcela_mantendo_prazo

        self.repository.session.add(emprestimo)
        await self.repository.session.commit()
        await self.repository.session.refresh(emprestimo)
        return emprestimo
