import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Emprestimo } from '../../../core/services/financeiro-api.service';
import { obterApiBaseUrl } from '../../../core/config/api.config';

export type ModalidadeAmortizacao = 'REDUZIR_PRAZO' | 'REDUZIR_PARCELA';

export interface SimulacaoAmortizacaoRequest {
  valor_aporte?: number | null;
  quantidade_parcelas_antecipar?: number | null;
  modalidade?: ModalidadeAmortizacao;
}

export interface ParcelaAntecipacaoItem {
  qtd_parcelas_antecipadas: number;
  numero_parcela: number;
  meses_ate_vencimento: number;
  data_vencimento: string | null;
  valor_nominal: number;
  valor_presente_hoje: number;
  desconto_juros: number;
  percentual_desconto: number;
  custo_acumulado_ate_aqui: number;
  economia_acumulada_ate_aqui: number;
}

export interface SimulacaoAmortizacaoResponse {
  emprestimo_id: number;
  modalidade: ModalidadeAmortizacao | string;
  valor_aporte: number;
  parcelas_ja_pagas: number;
  parcela_atual_numero: number;
  saldo_devedor_anterior: number;
  novo_saldo_devedor: number;
  taxa_juros_mensal_usada: number;
  valor_parcela_atual: number;
  parcelas_restantes_antes: number;
  parcelas_restantes_depois: number;
  parcelas_cheias_depois: number;
  valor_ultima_parcela_residual: number;
  parcelas_eliminadas: number;
  juros_economizados: number;
  quitado_integralmente: boolean;
  aporte_exato_proxima_parcela_inteira: number | null;
  diferenca_para_parcela_inteira: number | null;
  nova_parcela_mantendo_prazo: number;
  reducao_mensal_parcela: number;
  juros_economizados_reduzindo_prazo: number;
  juros_economizados_mantendo_prazo: number;
  data_quitacao_original: string | null;
  nova_data_quitacao: string | null;
  ultimas_parcelas_vp: ParcelaAntecipacaoItem[];
}

export interface EfetivarAmortizacaoRequest {
  valor_aporte: number;
  modalidade: ModalidadeAmortizacao;
}

@Injectable({ providedIn: 'root' })
export class EmprestimoApiService {
  private readonly http = inject(HttpClient);
  private readonly apiUrl = `${obterApiBaseUrl()}/emprestimos`;

  simularAmortizacao(
    emprestimoId: number,
    payload: SimulacaoAmortizacaoRequest
  ): Observable<SimulacaoAmortizacaoResponse> {
    return this.http.post<SimulacaoAmortizacaoResponse>(
      `${this.apiUrl}/${emprestimoId}/simular-amortizacao`,
      payload
    );
  }

  efetivarAmortizacao(
    emprestimoId: number,
    payload: EfetivarAmortizacaoRequest
  ): Observable<Emprestimo> {
    return this.http.post<Emprestimo>(
      `${this.apiUrl}/${emprestimoId}/amortizar`,
      payload
    );
  }
}
