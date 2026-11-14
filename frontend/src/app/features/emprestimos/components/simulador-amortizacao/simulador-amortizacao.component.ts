import {
  Component,
  Input,
  OnChanges,
  OnInit,
  SimpleChanges,
  inject,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { debounceTime, distinctUntilChanged, filter, switchMap } from 'rxjs/operators';
import {
  EmprestimoApiService,
  SimulacaoAmortizacaoResponse,
} from '../../services/emprestimo-api.service';

@Component({
  selector: 'app-simulador-amortizacao',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule],
  template: `
    <section class="simulador-card">
      <div class="simulador-top">
        <div>
          <h3>⚡ Simulador de Amortização Extraordinária (Contrato #{{ emprestimoId }})</h3>
          @if (resultado(); as res) {
            <p class="sub-text">
              Simulando a partir da <b>parcela atual #{{ res.parcela_atual_numero }}</b>
              ({{ res.parcelas_ja_pagas }} parcelas já pagas anteriormente)
            </p>
          }
        </div>
      </div>

      <form [formGroup]="form">
        <label for="valor_aporte">Valor do Aporte Extra para Abater 100% do Principal (R$)</label>
        <input
          id="valor_aporte"
          type="number"
          step="100"
          formControlName="valor_aporte"
          placeholder="Ex: 5000.00"
        />
      </form>

      @if (resultado(); as res) {
        <div class="resultado-grid">
          <div class="kpi">
            <span>Parcelas Finais Eliminadas</span>
            <strong>{{ res.parcelas_eliminadas }} parcelas</strong>
            <small>
              Restantes caem de {{ res.parcelas_restantes_antes }} para {{ res.parcelas_restantes_depois }}
            </small>
          </div>
          <div class="kpi destaque">
            <span>Economia Exata de Juros</span>
            <strong>{{ res.juros_economizados | currency:'BRL' }}</strong>
            <small>Juros futuros que deixam de existir</small>
          </div>
          <div class="kpi">
            <span>Novo Saldo Devedor</span>
            <strong>{{ res.novo_saldo_devedor | currency:'BRL' }}</strong>
            <small>Saldo atual antes: {{ res.saldo_devedor_anterior | currency:'BRL' }}</small>
          </div>
        </div>
      }
    </section>
  `,
})
export class SimuladorAmortizacaoComponent implements OnInit, OnChanges {
  @Input({ required: true }) emprestimoId!: number;
  @Input() saldoAtualReferencia?: number;

  private readonly fb = inject(FormBuilder);
  private readonly emprestimoApi = inject(EmprestimoApiService);

  readonly resultado = signal<SimulacaoAmortizacaoResponse | null>(null);

  readonly form = this.fb.nonNullable.group({
    valor_aporte: [5000, [Validators.required, Validators.min(0.01)]],
  });

  ngOnInit(): void {
    this.executarSimulacao(this.form.controls.valor_aporte.value);

    this.form.controls.valor_aporte.valueChanges
      .pipe(
        debounceTime(250),
        distinctUntilChanged(),
        filter(() => this.form.valid),
        switchMap((valor_aporte) =>
          this.emprestimoApi.simularAmortizacao(this.emprestimoId, { valor_aporte })
        )
      )
      .subscribe((res) => this.resultado.set(res));
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (
      (changes['emprestimoId'] && !changes['emprestimoId'].firstChange) ||
      (changes['saldoAtualReferencia'] && !changes['saldoAtualReferencia'].firstChange)
    ) {
      this.executarSimulacao(this.form.controls.valor_aporte.value);
    }
  }

  private executarSimulacao(valorAporte: number): void {
    if (!this.emprestimoId || !valorAporte || valorAporte <= 0) return;
    this.emprestimoApi
      .simularAmortizacao(this.emprestimoId, { valor_aporte: valorAporte })
      .subscribe((res) => this.resultado.set(res));
  }
}
