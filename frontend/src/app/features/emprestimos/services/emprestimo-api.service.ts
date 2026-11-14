import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface SimulacaoAmortizacaoRequest {
  valor_aporte: number;
}

export interface SimulacaoAmortizacaoResponse {
  emprestimo_id: number;
  valor_aporte: number;
  parcelas_ja_pagas: number;
  parcela_atual_numero: number;
  saldo_devedor_anterior: number;
  novo_saldo_devedor: number;
  parcelas_restantes_antes: number;
  parcelas_restantes_depois: number;
  parcelas_eliminadas: number;
  juros_economizados: number;
  quitado_integralmente: boolean;
}

@Injectable({ providedIn: 'root' })
export class EmprestimoApiService {
  private readonly http = inject(HttpClient);
  private readonly apiUrl = 'http://localhost:8020/api/v1/emprestimos';

  simularAmortizacao(
    emprestimoId: number,
    payload: SimulacaoAmortizacaoRequest
  ): Observable<SimulacaoAmortizacaoResponse> {
    return this.http.post<SimulacaoAmortizacaoResponse>(
      `${this.apiUrl}/${emprestimoId}/simular-amortizacao`,
      payload
    );
  }
}
