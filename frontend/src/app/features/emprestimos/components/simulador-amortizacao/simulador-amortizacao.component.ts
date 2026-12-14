import {
  Component,
  EventEmitter,
  Input,
  OnChanges,
  OnDestroy,
  OnInit,
  Output,
  SimpleChanges,
  inject,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Subscription } from 'rxjs';
import { debounceTime, filter, switchMap } from 'rxjs/operators';
import {
  EmprestimoApiService,
  ModalidadeAmortizacao,
  ParcelaAntecipacaoItem,
  SimulacaoAmortizacaoRequest,
  SimulacaoAmortizacaoResponse,
} from '../../services/emprestimo-api.service';
import { Emprestimo } from '../../../../core/services/financeiro-api.service';
import { InfoTipComponent } from '../../../../shared/components/info-tip/info-tip.component';

type ModoEntradaSimulador = 'VALOR' | 'PARCELAS';

@Component({
  selector: 'app-simulador-amortizacao',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, InfoTipComponent],
  template: `
    <section class="simulador-card">
      <div class="simulador-top">
        <div>
          <h3 class="simulador-title-row">
            <span>⚡ Simulador de Amortização Extraordinária (Contrato #{{ emprestimoId }})</span>
            <app-info-tip
              titulo="Como funciona a amortização antecipada"
              texto="Na Tabela Price, todo aporte extra abate 100% do Saldo Devedor Principal atual. Os juros das parcelas futuras são eliminados aplicando a Taxa Contratual Mensal (nunca o CET), trazendo as prestações de trás pra frente a Valor Presente (Art. 52 §2º do CDC)."
              formula="VP = Parcela / (1 + i)^meses"
            />
          </h3>
          @if (resultado(); as res) {
            <p class="sub-text">
              Simulando a partir da <b>parcela atual #{{ res.parcela_atual_numero }}</b>
              ({{ res.parcelas_ja_pagas }} pagas • restam {{ res.parcelas_restantes_antes }} parcelas)
            </p>
          }
        </div>
      </div>

      @if (saldoAtualReferencia !== undefined && saldoAtualReferencia <= 0) {
        <div class="info-banner-fixo mt-sm">
          ✅ Este contrato já está <b>integralmente quitado</b> (Saldo Devedor R$ 0,00).
        </div>
      } @else {
        <!-- Alternador: Modo de Entrada (Valor em R$ vs Últimas Parcelas) -->
        <div class="simulador-controls-stack">
          <div class="simulador-tabs-row">
            <button
              type="button"
              class="sim-tab-btn"
              [class.active]="modoEntrada() === 'VALOR'"
              (click)="definirModoEntrada('VALOR')"
            >
              💰 Aporte por Valor (R$)
            </button>
            <button
              type="button"
              class="sim-tab-btn"
              [class.active]="modoEntrada() === 'PARCELAS'"
              (click)="definirModoEntrada('PARCELAS')"
            >
              🗓️ Por Quantidade de Últimas Parcelas
            </button>
          </div>

          <!-- Alternador: Modalidade (Reduzir Prazo vs Reduzir Parcela) -->
          <div class="simulador-modalidade-row">
            <span class="sim-mod-label">
              Efeito no contrato:
              <app-info-tip
                titulo="Reduzir Prazo vs. Reduzir Parcela"
                texto="Reduzir Prazo mantém o valor da parcela mensal e elimina as últimas parcelas (gera economia máxima de juros). Reduzir Parcela mantém a mesma data final e diminui o valor cobrado todo mês."
              />
            </span>
            <div class="simulador-tabs-row">
              <button
                type="button"
                class="sim-tab-btn small"
                [class.active]="modalidade() === 'REDUZIR_PRAZO'"
                (click)="definirModalidade('REDUZIR_PRAZO')"
              >
                ✂️ Reduzir Prazo (Eliminar Últimas)
              </button>
              <button
                type="button"
                class="sim-tab-btn small"
                [class.active]="modalidade() === 'REDUZIR_PARCELA'"
                (click)="definirModalidade('REDUZIR_PARCELA')"
              >
                📉 Reduzir Valor da Parcela
              </button>
            </div>
          </div>

          <form [formGroup]="form" class="sim-input-form">
            @if (modoEntrada() === 'VALOR') {
              <label for="valor_aporte">
                <span class="label-with-tip">
                  Valor do Aporte Extra para Abater do Saldo Devedor (R$)
                  <app-info-tip
                    titulo="Aporte em Reais (R$)"
                    texto="Informe quanto pretende pagar hoje além da parcela normal. Esse valor vai 100% para reduzir o Principal (Saldo Devedor Atual)."
                  />
                </span>
                <input
                  id="valor_aporte"
                  type="number"
                  step="50"
                  min="0.01"
                  formControlName="valor_aporte"
                  placeholder="Ex: 5000.00"
                />
              </label>
            } @else {
              <label for="quantidade_parcelas_antecipar">
                <span class="label-with-tip">
                  Quantidade de Últimas Parcelas a Quitar (De Trás pra Frente)
                  <app-info-tip
                    titulo="Antecipação de Últimas Parcelas"
                    texto="Na Tabela Price, as últimas parcelas contêm quase apenas amortização e têm o maior desconto de juros porque vencem mais longe. O sistema calcula exatamente quanto custa quitá-las hoje."
                  />
                </span>
                <input
                  id="quantidade_parcelas_antecipar"
                  type="number"
                  step="1"
                  min="1"
                  formControlName="quantidade_parcelas_antecipar"
                  placeholder="Ex: 5"
                />
              </label>
            }
          </form>

          <!-- Atalhos Rápidos por Parcelas -->
          @if (resultado(); as res) {
            <div class="sim-quick-chips">
              <span class="sim-quick-label">Atalhos (últimas):</span>
              @for (qtd of atalhosParcelas(res.parcelas_restantes_antes); track qtd) {
                <button
                  type="button"
                  class="sim-chip-btn"
                  (click)="selecionarQtdParcelasRapido(qtd)"
                >
                  {{ qtd }} {{ qtd === 1 ? 'parcela' : 'parcelas' }}
                </button>
              }
              <button
                type="button"
                class="sim-chip-btn destaque"
                (click)="selecionarQtdParcelasRapido(res.parcelas_restantes_antes)"
              >
                🏁 Quitar Tudo ({{ res.parcelas_restantes_antes }}x)
              </button>
            </div>
          }
        </div>

        @if (erroSimulacao()) {
          <div class="auth-alert error mt-sm">
            <span>⚠️ {{ erroSimulacao() }}</span>
          </div>
        }

        @if (resultado(); as res) {
          <div class="resultado-grid">
            @if (res.modalidade === 'REDUZIR_PARCELA') {
              <div class="kpi">
                <span class="label-with-tip">
                  Nova Parcela Mensal
                  <app-info-tip
                    titulo="Recálculo com Mesmo Prazo"
                    texto="Mantendo todas as parcelas restantes até o fim original do contrato, sua prestação mensal cai com o novo saldo devedor menor."
                  />
                </span>
                <strong>{{ res.nova_parcela_mantendo_prazo | currency:'BRL' }}</strong>
                <small>
                  Cai {{ res.reducao_mensal_parcela | currency:'BRL' }}/mês (era {{ res.valor_parcela_atual | currency:'BRL' }})
                </small>
              </div>
            } @else {
              <div class="kpi">
                <span class="label-with-tip">
                  Parcelas Finais Eliminadas
                  <app-info-tip
                    titulo="Eliminação de Trás pra Frente"
                    texto="Mostra quantas prestações do final do contrato deixam de existir. Se o aporte não coincidir exatamente com parcelas inteiras, a última prestação restante fica com valor menor (residual)."
                  />
                </span>
                <strong>{{ res.parcelas_eliminadas }} parcelas</strong>
                <small>
                  Restantes caem de {{ res.parcelas_restantes_antes }} para {{ res.parcelas_restantes_depois }}
                  @if (res.valor_ultima_parcela_residual > 0) {
                    • ({{ res.parcelas_cheias_depois }} cheias + 1 residual de {{ res.valor_ultima_parcela_residual | currency:'BRL' }})
                  }
                </small>
              </div>
            }

            <div class="kpi destaque">
              <span class="label-with-tip">
                Economia Exata de Juros
                <app-info-tip
                  titulo="Juros Futuros Eliminados"
                  texto="Diferença exata entre o total de juros que você pagaria seguindo o contrato normal e o total de juros após este aporte extra."
                />
              </span>
              <strong>{{ res.juros_economizados | currency:'BRL' }}</strong>
              <small>
                @if (res.modalidade === 'REDUZIR_PARCELA') {
                  Reduzindo prazo economizaria {{ res.juros_economizados_reduzindo_prazo | currency:'BRL' }}
                } @else {
                  Mantendo prazo economizaria {{ res.juros_economizados_mantendo_prazo | currency:'BRL' }}
                }
              </small>
            </div>

            <div class="kpi">
              <span class="label-with-tip">
                Novo Saldo Devedor
                <app-info-tip
                  titulo="Principal Pós-Amortização"
                  texto="Saldo Devedor Anterior menos o aporte efetivo de {{ res.valor_aporte | currency:'BRL' }}."
                />
              </span>
              <strong>{{ res.novo_saldo_devedor | currency:'BRL' }}</strong>
              <small>
                Antes: {{ res.saldo_devedor_anterior | currency:'BRL' }}
                @if (res.nova_data_quitacao) {
                  • Quitação: {{ res.nova_data_quitacao | date:'MM/yyyy' }}
                }
              </small>
            </div>
          </div>

          @if (res.aporte_exato_proxima_parcela_inteira && res.diferenca_para_parcela_inteira) {
            <div class="sim-ajuste-banner">
              <span>
                💡 Faltam apenas <b>{{ res.diferenca_para_parcela_inteira | currency:'BRL' }}</b> para eliminar a parcela residual e fechar
                <b>{{ res.parcelas_eliminadas + 1 }} parcelas inteiras</b>!
              </span>
              <button
                type="button"
                class="btn-outline-sm"
                (click)="ajustarAporteExato(res.aporte_exato_proxima_parcela_inteira!)"
              >
                ⚡ Ajustar aporte para {{ res.aporte_exato_proxima_parcela_inteira | currency:'BRL' }}
              </button>
            </div>
          }

          <div class="sim-base-calculo-note">
            <span>
              📐 Base de cálculo: aporte de <b>{{ res.valor_aporte | currency:'BRL' }}</b> abatido sobre o Saldo Devedor Atual à
              <b>taxa contratual de {{ (res.taxa_juros_mensal_usada * 100) | number:'1.2-4' }}% a.m.</b> (sem IOF/CET).
              @if (res.data_quitacao_original && res.nova_data_quitacao && !res.quitado_integralmente) {
                Término previsto: {{ res.data_quitacao_original | date:'MM/yyyy' }} ➔ <b>{{ res.nova_data_quitacao | date:'MM/yyyy' }}</b>.
              }
            </span>
            <app-info-tip
              titulo="Por que não usa o CET na amortização?"
              texto="Pelo Art. 52 §2º do CDC e normas do Banco Central (Res. CMN 3.516/2007), o abatimento proporcional de juros na antecipação usa exclusivamente a taxa de juros remuneratórios pactuada no contrato. IOF e tarifas iniciais já foram quitados na contratação."
            />
          </div>

          <!-- Tabela Expansível: Desconto Parcela a Parcela (De Trás pra Frente) -->
          <div class="sim-actions-footer">
            <button
              type="button"
              class="btn-outline-sm"
              (click)="mostrarTabelaParcelas.set(!mostrarTabelaParcelas())"
            >
              {{
                mostrarTabelaParcelas()
                  ? '🔼 Ocultar Tabela Parcela a Parcela'
                  : '🔍 Ver Desconto Parcela a Parcela (De Trás pra Frente)'
              }}
            </button>

            @if (!confirmandoAplicacao()) {
              <button
                type="button"
                class="btn-primary btn-xs-inline"
                (click)="confirmandoAplicacao.set(true)"
              >
                ✔️ Aplicar esta Amortização no Contrato
              </button>
            } @else {
              <div class="sim-confirm-inline">
                <span>
                  Confirmar abate de <b>{{ res.valor_aporte | currency:'BRL' }}</b> ({{ res.modalidade === 'REDUZIR_PRAZO' ? 'Reduzir Prazo' : 'Reduzir Parcela' }})?
                </span>
                <button
                  type="button"
                  class="btn-primary btn-xs-inline"
                  [disabled]="aplicando()"
                  (click)="aplicarAmortizacaoNoContrato(res)"
                >
                  {{ aplicando() ? 'Aplicando...' : '✅ Sim, Confirmar' }}
                </button>
                <button
                  type="button"
                  class="btn-outline-sm"
                  (click)="confirmandoAplicacao.set(false)"
                >
                  Cancelar
                </button>
              </div>
            }
          </div>

          @if (mostrarTabelaParcelas() && res.ultimas_parcelas_vp.length > 0) {
            <div class="antecipacao-table-wrapper">
              <table class="data-table">
                <thead>
                  <tr>
                    <th>Parcela</th>
                    <th>Vencimento</th>
                    <th class="text-right">Nominal</th>
                    <th class="text-right">
                      Valor Hoje (VP)
                      <app-info-tip
                        titulo="Valor Presente da Parcela"
                        texto="Quanto custa quitar exclusivamente esta parcela hoje com o desconto dos juros futuros."
                      />
                    </th>
                    <th class="text-right">Desconto</th>
                    <th class="text-right">Acumulado p/ Quitar</th>
                    <th class="text-right">Ação</th>
                  </tr>
                </thead>
                <tbody>
                  @for (item of res.ultimas_parcelas_vp; track item.numero_parcela) {
                    <tr [class.row-highlighted]="item.custo_acumulado_ate_aqui <= res.valor_aporte">
                      <td>
                        <strong>#{{ item.numero_parcela }}</strong>
                        <small class="block-muted">{{ item.qtd_parcelas_antecipadas }}ª de trás p/ frente</small>
                      </td>
                      <td>{{ item.data_vencimento ? (item.data_vencimento | date:'MM/yyyy') : (item.meses_ate_vencimento + ' meses') }}</td>
                      <td class="text-right">{{ item.valor_nominal | currency:'BRL' }}</td>
                      <td class="text-right"><strong>{{ item.valor_presente_hoje | currency:'BRL' }}</strong></td>
                      <td class="text-right receita-text">
                        -{{ item.desconto_juros | currency:'BRL' }}
                        <small class="block-muted">({{ item.percentual_desconto | number:'1.1-2' }}% OFF)</small>
                      </td>
                      <td class="text-right">
                        <strong>{{ item.custo_acumulado_ate_aqui | currency:'BRL' }}</strong>
                        <small class="block-muted">Econ: {{ item.economia_acumulada_ate_aqui | currency:'BRL' }}</small>
                      </td>
                      <td class="text-right">
                        <button
                          type="button"
                          class="btn-edit-xs"
                          (click)="simularAteLinha(item)"
                        >
                          Simular {{ item.qtd_parcelas_antecipadas }}x
                        </button>
                      </td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          }
        }
      }
    </section>
  `,
})
export class SimuladorAmortizacaoComponent implements OnInit, OnChanges, OnDestroy {
  @Input({ required: true }) emprestimoId!: number;
  @Input() saldoAtualReferencia?: number;
  @Output() contratoAtualizado = new EventEmitter<Emprestimo>();

  private readonly fb = inject(FormBuilder);
  private readonly emprestimoApi = inject(EmprestimoApiService);

  readonly modoEntrada = signal<ModoEntradaSimulador>('VALOR');
  readonly modalidade = signal<ModalidadeAmortizacao>('REDUZIR_PRAZO');
  readonly resultado = signal<SimulacaoAmortizacaoResponse | null>(null);
  readonly erroSimulacao = signal<string>('');
  readonly mostrarTabelaParcelas = signal<boolean>(false);
  readonly confirmandoAplicacao = signal<boolean>(false);
  readonly aplicando = signal<boolean>(false);

  private sub?: Subscription;

  readonly form = this.fb.group({
    valor_aporte: [5000 as number | null, [Validators.min(0.01)]],
    quantidade_parcelas_antecipar: [1 as number | null, [Validators.min(1)]],
  });

  ngOnInit(): void {
    this.executarSimulacao();

    this.sub = this.form.valueChanges
      .pipe(
        debounceTime(250),
        filter(() => this.entradaValida()),
        switchMap(() =>
          this.emprestimoApi.simularAmortizacao(
            this.emprestimoId,
            this.montarPayload()
          )
        )
      )
      .subscribe({
        next: (res) => {
          this.erroSimulacao.set('');
          this.resultado.set(res);
        },
        error: (err) => {
          this.erroSimulacao.set(
            err?.error?.detail || 'Não foi possível simular a amortização.'
          );
        },
      });
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (
      (changes['emprestimoId'] && !changes['emprestimoId'].firstChange) ||
      (changes['saldoAtualReferencia'] && !changes['saldoAtualReferencia'].firstChange)
    ) {
      this.confirmandoAplicacao.set(false);
      this.erroSimulacao.set('');
      this.executarSimulacao();
    }
  }

  ngOnDestroy(): void {
    this.sub?.unsubscribe();
  }

  atalhosParcelas(restantes: number): number[] {
    const base = [1, 3, 5, 10].filter((q) => q < restantes);
    return base.length > 0 ? base : [];
  }

  definirModoEntrada(modo: ModoEntradaSimulador): void {
    this.modoEntrada.set(modo);
    this.confirmandoAplicacao.set(false);
    this.executarSimulacao();
  }

  definirModalidade(mod: ModalidadeAmortizacao): void {
    this.modalidade.set(mod);
    this.confirmandoAplicacao.set(false);
    this.executarSimulacao();
  }

  selecionarQtdParcelasRapido(qtd: number): void {
    if (qtd < 1) return;
    this.modoEntrada.set('PARCELAS');
    this.confirmandoAplicacao.set(false);
    this.form.patchValue({ quantidade_parcelas_antecipar: qtd }, { emitEvent: false });
    this.executarSimulacao();
  }

  ajustarAporteExato(valor: number): void {
    this.modoEntrada.set('VALOR');
    this.confirmandoAplicacao.set(false);
    this.form.patchValue({ valor_aporte: Number(valor.toFixed(2)) }, { emitEvent: false });
    this.executarSimulacao();
  }

  simularAteLinha(item: ParcelaAntecipacaoItem): void {
    this.selecionarQtdParcelasRapido(item.qtd_parcelas_antecipadas);
  }

  aplicarAmortizacaoNoContrato(res: SimulacaoAmortizacaoResponse): void {
    if (this.aplicando()) return;
    this.aplicando.set(true);
    this.erroSimulacao.set('');
    this.emprestimoApi
      .efetivarAmortizacao(this.emprestimoId, {
        valor_aporte: Number(res.valor_aporte),
        modalidade: this.modalidade(),
      })
      .subscribe({
        next: (empAtualizado) => {
          this.aplicando.set(false);
          this.confirmandoAplicacao.set(false);
          this.contratoAtualizado.emit(empAtualizado);
        },
        error: (err) => {
          this.aplicando.set(false);
          this.erroSimulacao.set(
            err?.error?.detail || 'Falha ao aplicar amortização no contrato.'
          );
        },
      });
  }

  private entradaValida(): boolean {
    if (!this.emprestimoId) return false;
    if (this.saldoAtualReferencia !== undefined && this.saldoAtualReferencia <= 0) {
      return false;
    }
    if (this.modoEntrada() === 'VALOR') {
      const val = Number(this.form.controls.valor_aporte.value || 0);
      return val > 0;
    }
    const qtd = Number(this.form.controls.quantidade_parcelas_antecipar.value || 0);
    return Number.isInteger(qtd) && qtd >= 1;
  }

  private montarPayload(): SimulacaoAmortizacaoRequest {
    if (this.modoEntrada() === 'PARCELAS') {
      return {
        quantidade_parcelas_antecipar: Number(
          this.form.controls.quantidade_parcelas_antecipar.value || 1
        ),
        modalidade: this.modalidade(),
      };
    }
    return {
      valor_aporte: Number(this.form.controls.valor_aporte.value || 0),
      modalidade: this.modalidade(),
    };
  }

  private executarSimulacao(): void {
    if (!this.entradaValida()) {
      if (this.saldoAtualReferencia !== undefined && this.saldoAtualReferencia <= 0) {
        this.resultado.set(null);
      }
      return;
    }
    this.emprestimoApi
      .simularAmortizacao(this.emprestimoId, this.montarPayload())
      .subscribe({
        next: (res) => {
          this.erroSimulacao.set('');
          this.resultado.set(res);
        },
        error: (err) => {
          this.erroSimulacao.set(
            err?.error?.detail || 'Não foi possível simular a amortização.'
          );
        },
      });
  }
}
