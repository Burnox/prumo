import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import {
  CartaoCredito,
  Categoria,
  Emprestimo,
  FinanceiroApiService,
  GastoCategoriaItem,
  ImportacaoExtratoCsvResponse,
  RelatorioMensalResponse,
  Renda,
  RendaResumo,
  TipoRenda,
  TipoTransacao,
  Transacao,
  UsuarioConta,
} from './core/services/financeiro-api.service';
import { TOKEN_STORAGE_KEY } from './app.config';
import { SimuladorAmortizacaoComponent } from './features/emprestimos/components/simulador-amortizacao/simulador-amortizacao.component';

type AbaAtiva =
  | 'dashboard'
  | 'gasto_mensal'
  | 'credito'
  | 'renda'
  | 'cartoes'
  | 'emprestimos'
  | 'conta';
type MeioPagamento = 'DEBITO_PIX' | 'CARTAO_CREDITO';
type ModoAuth = 'LOGIN' | 'REGISTRO' | 'VERIFICAR_EMAIL' | 'ESQUECI_SENHA' | 'RESETAR_SENHA';

interface FatiaDonut {
  item: GastoCategoriaItem;
  dashArray: string;
  dashOffset: number;
}

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    ReactiveFormsModule,
    SimuladorAmortizacaoComponent,
  ],
  template: `
    @if (!usuarioLogado()) {
      <!-- ================= TELA DE AUTENTICAÇÃO (LOGIN / CADASTRO / VERIFICAÇÃO) ================= -->
      <div class="auth-screen">
        <div class="auth-card">
          <div class="auth-brand">
            <div class="brand-logo prumo-emblem">
              <svg viewBox="0 0 64 64" class="prumo-svg" aria-hidden="true">
                <defs>
                  <linearGradient id="prumoEmeraldAuth" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#34D399" />
                    <stop offset="100%" stop-color="#059669" />
                  </linearGradient>
                  <linearGradient id="prumoSapphireAuth" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#60A5FA" />
                    <stop offset="100%" stop-color="#2563EB" />
                  </linearGradient>
                  <linearGradient id="prumoAmberAuth" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#FBBF24" />
                    <stop offset="100%" stop-color="#D97706" />
                  </linearGradient>
                </defs>
                <circle cx="32" cy="8" r="3.2" fill="#34D399" />
                <line x1="32" y1="11" x2="32" y2="18" stroke="#34D399" stroke-width="2.4" stroke-linecap="round" />
                <polygon points="32,16 12,33 32,57" fill="url(#prumoEmeraldAuth)" />
                <polygon points="32,16 12,33 32,33" fill="url(#prumoSapphireAuth)" opacity="0.55" />
                <polygon points="32,16 52,33 32,57" fill="#047857" />
                <polygon points="32,16 52,33 32,33" fill="url(#prumoAmberAuth)" opacity="0.9" />
                <line x1="32" y1="16" x2="32" y2="57" stroke="#ECFDF5" stroke-width="1.6" stroke-opacity="0.75" />
              </svg>
            </div>
            <div>
              <h1>Prumo</h1>
              <span>Gestão Pessoal de Caixa, Crédito & Patrimônio</span>
            </div>
          </div>

          <div class="auth-tabs">
            <button
              type="button"
              [class.active]="modoAuth() === 'LOGIN'"
              (click)="alternarModoAuth('LOGIN')"
            >
              Entrar
            </button>
            <button
              type="button"
              [class.active]="modoAuth() === 'REGISTRO'"
              (click)="alternarModoAuth('REGISTRO')"
            >
              Criar Conta
            </button>
            <button
              type="button"
              [class.active]="modoAuth() === 'VERIFICAR_EMAIL'"
              (click)="alternarModoAuth('VERIFICAR_EMAIL')"
            >
              Confirmar E-mail
            </button>
          </div>

          @if (authMensagem()) {
            <div class="auth-alert success">
              <span>{{ authMensagem() }}</span>
              @if (tokenDevGerado()) {
                <button
                  type="button"
                  class="btn-primary btn-xs-inline"
                  (click)="usarTokenDevRapido()"
                >
                  ⚡ Aplicar Código Agora (Modo Dev)
                </button>
              }
            </div>
          }

          @if (authErro()) {
            <div class="auth-alert error">
              <span>⚠️ {{ authErro() }}</span>
            </div>
          }

          @if (modoAuth() === 'LOGIN') {
            <form [formGroup]="formLogin" (ngSubmit)="submeterLogin()" class="form-stack">
              <label>
                E-mail
                <input type="email" formControlName="email" placeholder="seu@email.com" />
              </label>
              <label>
                Senha
                <input type="password" formControlName="senha" placeholder="••••••••" />
              </label>
              <button type="submit" class="btn-primary" [disabled]="formLogin.invalid || authCarregando()">
                {{ authCarregando() ? 'Entrando...' : 'Entrar na Minha Conta' }}
              </button>
              <div class="auth-links-row">
                <button type="button" class="btn-link" (click)="alternarModoAuth('ESQUECI_SENHA')">
                  Esqueci minha senha
                </button>
                <button type="button" class="btn-outline-sm" (click)="preencherContaDonoDemo()">
                  ⚡ Entrar com Conta Principal (Bruno)
                </button>
              </div>
            </form>
          }

          @if (modoAuth() === 'REGISTRO') {
            <form [formGroup]="formRegistro" (ngSubmit)="submeterRegistro()" class="form-stack">
              <label>
                Seu Nome
                <input type="text" formControlName="nome" placeholder="Ex: Maria Silva" />
              </label>
              <label>
                E-mail
                <input type="email" formControlName="email" placeholder="maria@email.com" />
              </label>
              <label>
                Senha (mínimo 8 caracteres)
                <input type="password" formControlName="senha" placeholder="Mínimo de 8 caracteres" />
              </label>
              <button type="submit" class="btn-primary" [disabled]="formRegistro.invalid || authCarregando()">
                {{ authCarregando() ? 'Criando conta...' : 'Criar Conta Gratuita' }}
              </button>
            </form>
          }

          @if (modoAuth() === 'VERIFICAR_EMAIL') {
            <form [formGroup]="formVerificarEmail" (ngSubmit)="submeterVerificacaoEmail()" class="form-stack">
              <p class="sub-text">
                Cole abaixo o código enviado para seu e-mail (em ambiente local, disponível em
                <a href="http://localhost:8025" target="_blank" rel="noopener">Mailpit :8025</a>):
              </p>
              <label>
                Código de Verificação
                <input type="text" formControlName="token" placeholder="Cole o código de verificação..." />
              </label>
              <button type="submit" class="btn-primary" [disabled]="formVerificarEmail.invalid || authCarregando()">
                Confirmar E-mail e Entrar
              </button>
            </form>
          }

          @if (modoAuth() === 'ESQUECI_SENHA') {
            <form [formGroup]="formEsqueciSenha" (ngSubmit)="submeterEsqueciSenha()" class="form-stack">
              <label>
                Digite seu e-mail para receber o código de redefinição
                <input type="email" formControlName="email" placeholder="seu@email.com" />
              </label>
              <div class="form-buttons">
                <button type="submit" class="btn-primary" [disabled]="formEsqueciSenha.invalid || authCarregando()">
                  Enviar Código de Recuperação
                </button>
                <button type="button" class="btn-outline" (click)="alternarModoAuth('RESETAR_SENHA')">
                  Já tenho o código
                </button>
              </div>
            </form>
          }

          @if (modoAuth() === 'RESETAR_SENHA') {
            <form [formGroup]="formResetarSenha" (ngSubmit)="submeterResetarSenha()" class="form-stack">
              <label>
                Código de Recuperação
                <input type="text" formControlName="token" placeholder="Código recebido por e-mail" />
              </label>
              <label>
                Nova Senha (mínimo 8 caracteres)
                <input type="password" formControlName="nova_senha" placeholder="Nova senha segura" />
              </label>
              <button type="submit" class="btn-primary" [disabled]="formResetarSenha.invalid || authCarregando()">
                Redefinir Senha
              </button>
            </form>
          }
        </div>
      </div>
    } @else {
    <div class="app-layout" [class.sidebar-collapsed]="!sidebarAberta()">
      <!-- ================= MENU LATERAL (SIDEBAR) ================= -->
      <aside class="sidebar">
        <div class="sidebar-brand">
          <div class="brand-left">
            <div class="brand-logo prumo-emblem" title="Prumo — Caixa, Crédito & Patrimônio em Equilíbrio">
              <svg viewBox="0 0 64 64" class="prumo-svg" aria-hidden="true">
                <defs>
                  <linearGradient id="prumoEmerald" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#34D399" />
                    <stop offset="100%" stop-color="#059669" />
                  </linearGradient>
                  <linearGradient id="prumoSapphire" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#60A5FA" />
                    <stop offset="100%" stop-color="#2563EB" />
                  </linearGradient>
                  <linearGradient id="prumoAmber" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#FBBF24" />
                    <stop offset="100%" stop-color="#D97706" />
                  </linearGradient>
                </defs>
                <!-- Eixo Superior do Prumo -->
                <circle cx="32" cy="8" r="3.2" fill="#34D399" />
                <line x1="32" y1="11" x2="32" y2="18" stroke="#34D399" stroke-width="2.4" stroke-linecap="round" />
                <!-- Faceta Esquerda: Caixa Hoje (Esmeralda / Safira) -->
                <polygon points="32,16 12,33 32,57" fill="url(#prumoEmerald)" />
                <polygon points="32,16 12,33 32,33" fill="url(#prumoSapphire)" opacity="0.55" />
                <!-- Faceta Direita: Crédito & Futuro (Esmeralda Escuro / Âmbar) -->
                <polygon points="32,16 52,33 32,57" fill="#047857" />
                <polygon points="32,16 52,33 32,33" fill="url(#prumoAmber)" opacity="0.9" />
                <!-- Linha Central de Equilíbrio (Fio de Prumo) -->
                <line x1="32" y1="16" x2="32" y2="57" stroke="#ECFDF5" stroke-width="1.6" stroke-opacity="0.75" />
              </svg>
            </div>
            @if (sidebarAberta()) {
              <div class="brand-text">
                <div class="brand-title-row">
                  <h1>Prumo</h1>
                  <span class="brand-tag">{{ usuarioLogado()?.plano_atual?.codigo || 'FREE' }}</span>
                </div>
                <span>{{ usuarioLogado()?.perfil?.nome_exibicao || usuarioLogado()?.nome }}</span>
              </div>
            }
          </div>
          <button
            type="button"
            class="sidebar-toggle-btn"
            (click)="sidebarAberta.set(!sidebarAberta())"
            [title]="sidebarAberta() ? 'Recolher menu lateral' : 'Expandir menu lateral'"
          >
            {{ sidebarAberta() ? '◀' : '▶' }}
          </button>
        </div>

        <!-- Seletor Rápido de Competência no Menu Lateral -->
        @if (sidebarAberta()) {
          <div class="sidebar-period-card">
            <div class="sidebar-period-top">
              <button type="button" class="period-Quick-nav" (click)="navegarMes(-1)" title="Mês anterior">
                ❮
              </button>
              <strong>{{ nomeMesAtual() }} / {{ anoSelecionado() }}</strong>
              <button type="button" class="period-Quick-nav" (click)="navegarMes(1)" title="Próximo mês">
                ❯
              </button>
            </div>
            <div class="sidebar-period-selects">
              <select [ngModel]="mesSelecionado()" (ngModelChange)="alterarMes($event)">
                @for (m of meses; track m.valor) {
                  <option [ngValue]="m.valor">{{ m.nome }}</option>
                }
              </select>
              <select [ngModel]="anoSelecionado()" (ngModelChange)="alterarAno($event)">
                <option [ngValue]="2025">2025</option>
                <option [ngValue]="2026">2026</option>
                <option [ngValue]="2027">2027</option>
                <option [ngValue]="2028">2028</option>
              </select>
            </div>
          </div>
        }

        <div class="sidebar-nav-groups">
          <div class="nav-group">
            @if (sidebarAberta()) {
              <span class="nav-group-label">Acompanhamento do Mês</span>
            }

            <button
              type="button"
              class="sidebar-link"
              [class.active]="abaAtiva() === 'dashboard'"
              (click)="irParaAba('dashboard')"
              title="Dashboard Geral & Cortes"
            >
              <span class="nav-icon">📊</span>
              @if (sidebarAberta()) {
                <div class="nav-link-content">
                  <span class="nav-title">Dashboard Geral</span>
                  <small>Resumo & Regra 50-30-20</small>
                </div>
              }
            </button>

            <button
              type="button"
              class="sidebar-link"
              [class.active]="abaAtiva() === 'gasto_mensal'"
              (click)="irParaAba('gasto_mensal')"
              title="Gasto Mensal (Débito/PIX + Fatura do Mês Anterior)"
            >
              <span class="nav-icon">🏦</span>
              @if (sidebarAberta()) {
                <div class="nav-link-content">
                  <span class="nav-title">Gasto Mensal (Caixa)</span>
                  <small>Débito/PIX + Fatura {{ nomeMesAnterior() }}</small>
                </div>
                @if (relatorio(); as rel) {
                  <span class="nav-badge-pill">{{ rel.total_gasto_mensal_caixa | currency:'BRL':'symbol':'1.0-0' }}</span>
                }
              }
            </button>

            <button
              type="button"
              class="sidebar-link"
              [class.active]="abaAtiva() === 'credito'"
              (click)="irParaAba('credito')"
              title="Compras no Crédito (Detalhamento da Fatura do Mês)"
            >
              <span class="nav-icon">💳</span>
              @if (sidebarAberta()) {
                <div class="nav-link-content">
                  <span class="nav-title">Compras no Crédito</span>
                  <small>Fatura de {{ nomeMesAtual() }} ({{ transacoesCreditoTotal().length }})</small>
                </div>
                @if (relatorio(); as rel) {
                  <span class="nav-badge-pill credit">{{ rel.despesas_cartao_credito | currency:'BRL':'symbol':'1.0-0' }}</span>
                }
              }
            </button>
          </div>

          <div class="nav-group">
            @if (sidebarAberta()) {
              <span class="nav-group-label">Planejamento & Conta</span>
            }

            <button
              type="button"
              class="sidebar-link"
              [class.active]="abaAtiva() === 'renda'"
              (click)="irParaAba('renda')"
              title="Minha Renda (Fixa & Variável)"
            >
              <span class="nav-icon">💰</span>
              @if (sidebarAberta()) {
                <div class="nav-link-content">
                  <span class="nav-title">Minha Renda</span>
                  <small>Renda Fixa Mensal & Variável</small>
                </div>
                @if (rendaResumo(); as rr) {
                  <span class="nav-badge-pill">{{ rr.total_renda_fixa_mensal | currency:'BRL':'symbol':'1.0-0' }}</span>
                }
              }
            </button>

            <button
              type="button"
              class="sidebar-link"
              [class.active]="abaAtiva() === 'emprestimos'"
              (click)="irParaAba('emprestimos')"
              title="Empréstimos & Simulador Price"
            >
              <span class="nav-icon">🏛️</span>
              @if (sidebarAberta()) {
                <div class="nav-link-content">
                  <span class="nav-title">Empréstimos</span>
                  <small>Contratos & Tabela Price</small>
                </div>
                <span class="nav-count">{{ emprestimos().length }}</span>
              }
            </button>

            <button
              type="button"
              class="sidebar-link"
              [class.active]="abaAtiva() === 'cartoes'"
              (click)="irParaAba('cartoes')"
              title="Meus Cartões de Crédito"
            >
              <span class="nav-icon">⚙️</span>
              @if (sidebarAberta()) {
                <div class="nav-link-content">
                  <span class="nav-title">Meus Cartões</span>
                  <small>Limites, Fechamento & Vencimento</small>
                </div>
                <span class="nav-count">{{ cartoes().length }}</span>
              }
            </button>

            <button
              type="button"
              class="sidebar-link"
              [class.active]="abaAtiva() === 'conta'"
              (click)="irParaAba('conta')"
              title="Minha Conta, Perfil & Plano"
            >
              <span class="nav-icon">👤</span>
              @if (sidebarAberta()) {
                <div class="nav-link-content">
                  <span class="nav-title">Minha Conta</span>
                  <small>Perfil, Cartões, Plano & LGPD</small>
                </div>
              }
            </button>
          </div>
        </div>

        @if (sidebarAberta() && relatorio(); as rel) {
          <div class="sidebar-footer-card">
            <div class="sf-row">
              <span>Saldo Caixa ({{ nomeMesAtual() }}):</span>
              <strong [class.negativo]="rel.saldo_mensal_caixa < 0" [class.positivo]="rel.saldo_mensal_caixa >= 0">
                {{ rel.saldo_mensal_caixa | currency:'BRL' }}
              </strong>
            </div>
            <div class="sf-row">
              <span>Fatura {{ nomeMesAnterior() }} (paga agora):</span>
              <strong>{{ rel.fatura_cartao_mes_anterior | currency:'BRL' }}</strong>
            </div>
            <div class="sf-row">
              <span>Crédito {{ nomeMesAtual() }} (p/ {{ nomeProximoMes() }}):</span>
              <strong class="amber">{{ rel.despesas_cartao_credito | currency:'BRL' }}</strong>
            </div>
            <div class="sf-user-row">
              <small>{{ usuarioLogado()?.email }}</small>
              <button type="button" class="btn-logout-xs" (click)="sairDaConta()">Sair</button>
            </div>
          </div>
        }
      </aside>

      <!-- ================= ÁREA PRINCIPAL ================= -->
      <div class="workspace-wrapper">
        <!-- Barra Superior Contextual -->
        <header class="workspace-header">
          <div class="workspace-title-block">
            @switch (abaAtiva()) {
              @case ('dashboard') {
                <h2>📊 Dashboard Financeiro — {{ nomeMesAtual() }}/{{ anoSelecionado() }}</h2>
                <p>
                  Visão consolidada do mês: Receitas, Gastos no Débito/PIX, Fatura de {{ nomeMesAnterior() }} paga em {{ nomeMesAtual() }} e Compras no Crédito de {{ nomeMesAtual() }}
                </p>
              }
              @case ('gasto_mensal') {
                <h2>🏦 Gasto Mensal (Caixa) — {{ nomeMesAtual() }}/{{ anoSelecionado() }}</h2>
                <p>
                  Compras no <b>Débito / PIX</b> de <b>{{ nomeMesAtual() }}</b> + Valor total da <b>Fatura do Cartão de {{ nomeMesAnterior() }}</b> (que é paga em {{ nomeMesAtual() }})
                </p>
              }
              @case ('credito') {
                <h2>💳 Compras no Crédito — {{ nomeMesAtual() }}/{{ anoSelecionado() }}</h2>
                <p>
                  Detalhamento de todas as compras passadas no <b>Cartão de Crédito em {{ nomeMesAtual() }}</b> (fatura que será paga em <b>{{ nomeProximoMes() }}</b>)
                </p>
              }
              @case ('renda') {
                <h2>💰 Minha Renda (Fixa & Variável)</h2>
                <p>Cadastre suas fontes de renda fixa (sincronizadas automaticamente na receita de cada mês) e variáveis</p>
              }
              @case ('emprestimos') {
                <h2>🏛️ Empréstimos & Simulador de Amortização (Tabela Price)</h2>
                <p>Acompanhe contratos em andamento e simule amortizações extraordinárias</p>
              }
              @case ('cartoes') {
                <h2>⚙️ Meus Cartões de Crédito</h2>
                <p>Configure limites, dias de fechamento e vencimento dos cartões vinculados à sua conta</p>
              }
              @case ('conta') {
                <h2>👤 Minha Conta, Perfil & Plano</h2>
                <p>Gerencie seus dados pessoais, cartões vinculados, assinatura ({{ usuarioLogado()?.plano_atual?.nome }}) e privacidade (LGPD)</p>
              }
            }
          </div>

          <div class="header-controls">
            @if (alertaGlobal()) {
              <div class="global-toast-banner" (click)="alertaGlobal.set('')">
                <span>{{ alertaGlobal() }}</span>
                <button type="button" class="btn-icon-sm">✕</button>
              </div>
            }
            <div class="period-bar-compact">
              <button type="button" class="nav-arrow-btn" (click)="navegarMes(-1)" title="Mês anterior">
                ❮ {{ nomeMesAnterior() }}
              </button>
              <div class="period-current-selects">
                <select [ngModel]="mesSelecionado()" (ngModelChange)="alterarMes($event)">
                  @for (m of meses; track m.valor) {
                    <option [ngValue]="m.valor">{{ m.nome }}</option>
                  }
                </select>
                <select [ngModel]="anoSelecionado()" (ngModelChange)="alterarAno($event)">
                  <option [ngValue]="2025">2025</option>
                  <option [ngValue]="2026">2026</option>
                  <option [ngValue]="2027">2027</option>
                  <option [ngValue]="2028">2028</option>
                </select>
              </div>
              <button type="button" class="nav-arrow-btn" (click)="navegarMes(1)" title="Próximo mês">
                {{ nomeProximoMes() }} ❯
              </button>
            </div>
          </div>
        </header>

        <main class="main-content">
          <!-- ================= PÁGINA 1: DASHBOARD GERAL ================= -->
          @if (abaAtiva() === 'dashboard' && relatorio(); as rel) {
            <section class="kpi-grid">
              <div class="kpi-card receita">
                <div class="kpi-header">
                  <span>Receitas em {{ nomeMesAtual() }}</span>
                  <span class="badge-icon">📈</span>
                </div>
                <strong>{{ rel.total_receitas | currency:'BRL' }}</strong>
                <small>Salário Líquido + Receitas Extras do mês</small>
              </div>

              <div class="kpi-card saldo">
                <div class="kpi-header">
                  <span>Gastos no Débito / PIX ({{ nomeMesAtual() }})</span>
                  <span class="badge-icon">🏦</span>
                </div>
                <strong>{{ rel.despesas_debito_pix_total | currency:'BRL' }}</strong>
                <small>
                  Fixos: {{ rel.despesas_fixas | currency:'BRL' }} | Variáveis: {{ rel.despesas_variaveis_vista | currency:'BRL' }}
                </small>
              </div>

              <div class="kpi-card fatura-anterior">
                <div class="kpi-header">
                  <span>Fatura Paga em {{ nomeMesAtual() }} (Ref. {{ nomeMesAnterior() }})</span>
                  <span class="badge-icon">🧾</span>
                </div>
                <strong>{{ rel.fatura_cartao_mes_anterior | currency:'BRL' }}</strong>
                <div class="kpi-card-footer-link">
                  <small>Compras no crédito feitas em {{ nomeMesAnterior() }}</small>
                  <button
                    type="button"
                    class="btn-link-xs"
                    (click)="irParaFaturaDeMes(rel.mes_anterior, rel.ano_anterior)"
                  >
                    Ver compras de {{ nomeMesAnterior() }} ➔
                  </button>
                </div>
              </div>

              <div class="kpi-card despesa">
                <div class="kpi-header">
                  <span>Total Gasto Mensal ({{ nomeMesAtual() }})</span>
                  <span class="badge-icon">💸</span>
                </div>
                <strong>{{ rel.total_gasto_mensal_caixa | currency:'BRL' }}</strong>
                <small>
                  Saldo livre no mês:
                  <b [class.negativo-inline]="rel.saldo_mensal_caixa < 0" [class.positivo-inline]="rel.saldo_mensal_caixa >= 0">
                    {{ rel.saldo_mensal_caixa | currency:'BRL' }} ({{ rel.taxa_poupanca_caixa_pct }}%)
                  </b>
                </small>
              </div>

              <div class="kpi-card cartao">
                <div class="kpi-header">
                  <span>Compras no Crédito ({{ nomeMesAtual() }})</span>
                  <span class="badge-icon">💳</span>
                </div>
                <strong>{{ rel.despesas_cartao_credito | currency:'BRL' }}</strong>
                <div class="kpi-card-footer-link">
                  <small>Fatura que será paga em {{ nomeProximoMes() }}</small>
                  <button
                    type="button"
                    class="btn-link-xs"
                    (click)="irParaAba('credito')"
                  >
                    Detalhar {{ rel.quantidade_compras_credito }} compra(s) ➔
                  </button>
                </div>
              </div>
            </section>

            <section class="charts-grid">
              <div class="panel">
                <div class="panel-header">
                  <div>
                    <h2>Distribuição do Gasto Mensal ({{ nomeMesAtual() }})</h2>
                    <p>
                      Débito/PIX de {{ nomeMesAtual() }} + Fatura de {{ nomeMesAnterior() }} paga neste mês
                    </p>
                  </div>
                  <div class="panel-header-actions">
                    <button
                      type="button"
                      class="btn-outline-sm"
                      (click)="expandirFaturaNoGraficoCaixa.set(!expandirFaturaNoGraficoCaixa())"
                    >
                      {{
                        expandirFaturaNoGraficoCaixa()
                          ? '📦 Resumir Fatura de ' + nomeMesAnterior()
                          : '🔍 Expandir Categorias da Fatura de ' + nomeMesAnterior()
                      }}
                    </button>
                  </div>
                </div>

                @if (categoriasCaixaAtivas().length > 0) {
                  <div class="donut-layout">
                    <div class="donut-wrapper">
                      <svg viewBox="0 0 42 42" class="donut-svg">
                        <circle
                          cx="21"
                          cy="21"
                          r="15.91549430918954"
                          fill="transparent"
                          stroke="#f1f5f9"
                          stroke-width="6"
                        ></circle>
                        @for (fatia of fatiasDonutCaixa(); track fatia.item.categoria_id) {
                          <circle
                            cx="21"
                            cy="21"
                            r="15.91549430918954"
                            fill="transparent"
                            [attr.stroke]="fatia.item.cor"
                            stroke-width="6"
                            [attr.stroke-dasharray]="fatia.dashArray"
                            [attr.stroke-dashoffset]="fatia.dashOffset"
                          >
                            <title>
                              {{ fatia.item.categoria_nome }}: {{ fatia.item.total | currency:'BRL' }} ({{ fatia.item.percentual_despesas }}%)
                            </title>
                          </circle>
                        }
                      </svg>
                      <div class="donut-center">
                        <span>Gasto Mensal</span>
                        <strong>{{ rel.total_gasto_mensal_caixa | currency:'BRL' }}</strong>
                      </div>
                    </div>

                    <div class="category-legend">
                      @for (cat of categoriasCaixaAtivas(); track cat.categoria_id) {
                        <div class="legend-item">
                          <div class="legend-label">
                            <span class="color-dot" [style.background]="cat.cor"></span>
                            <span class="cat-icon">{{ cat.icone }}</span>
                            <div>
                              <strong>{{ cat.categoria_nome }}</strong>
                              <small>{{ cat.quantidade_lancamentos }} lançamento(s)</small>
                            </div>
                          </div>
                          <div class="legend-values">
                            <strong>{{ cat.total | currency:'BRL' }}</strong>
                            <div class="mini-bar-track">
                              <div
                                class="mini-bar-fill"
                                [style.width.%]="cat.percentual_despesas"
                                [style.background]="cat.cor"
                              ></div>
                            </div>
                            <small>{{ cat.percentual_despesas }}% dos gastos ({{ cat.percentual_receitas }}% da renda)</small>
                          </div>
                        </div>
                      }
                    </div>
                  </div>
                } @else {
                  <p class="empty-state">Nenhum gasto registrado para o caixa deste mês.</p>
                }
              </div>

              <div class="panel">
                <div class="panel-header">
                  <div>
                    <h2>Diagnóstico Orçamentário (Regra 50-30-20)</h2>
                    <p>Equilíbrio do caixa de {{ nomeMesAtual() }} (Débito/PIX + Fatura de {{ nomeMesAnterior() }})</p>
                  </div>
                </div>

                <div class="rule-bars">
                  <div class="rule-item">
                    <div class="rule-top">
                      <span>🏠 Despesas Fixas em Conta (Meta: máx 50%)</span>
                      <strong [class.alerta]="rel.regra_50_30_20.gastos_fixos_pct > 50">
                        {{ rel.regra_50_30_20.gastos_fixos_pct }}% ({{ rel.regra_50_30_20.gastos_fixos_valor | currency:'BRL' }})
                      </strong>
                    </div>
                    <div class="progress-track">
                      <div
                        class="progress-fill fixo"
                        [class.excedido]="rel.regra_50_30_20.gastos_fixos_pct > 50"
                        [style.width.%]="minPct(rel.regra_50_30_20.gastos_fixos_pct)"
                      ></div>
                      <div class="meta-marker" style="left: 50%" title="Meta 50%"></div>
                    </div>
                  </div>

                  <div class="rule-item">
                    <div class="rule-top">
                      <span>🎉 Variáveis Débito/PIX + Fatura {{ nomeMesAnterior() }} (Meta: máx 30%)</span>
                      <strong [class.alerta]="rel.regra_50_30_20.gastos_variaveis_pct > 30">
                        {{ rel.regra_50_30_20.gastos_variaveis_pct }}% ({{ rel.regra_50_30_20.gastos_variaveis_valor | currency:'BRL' }})
                      </strong>
                    </div>
                    <div class="progress-track">
                      <div
                        class="progress-fill variavel"
                        [class.excedido]="rel.regra_50_30_20.gastos_variaveis_pct > 30"
                        [style.width.%]="minPct(rel.regra_50_30_20.gastos_variaveis_pct)"
                      ></div>
                      <div class="meta-marker" style="left: 30%" title="Meta 30%"></div>
                    </div>
                  </div>

                  <div class="rule-item">
                    <div class="rule-top">
                      <span>🚀 Saldo Livre & Poupança (Meta: mín 20%)</span>
                      <strong [class.positivo]="rel.regra_50_30_20.reserva_poupanca_pct >= 20">
                        {{ rel.regra_50_30_20.reserva_poupanca_pct }}% ({{ rel.regra_50_30_20.reserva_poupanca_valor | currency:'BRL' }})
                      </strong>
                    </div>
                    <div class="progress-track">
                      <div
                        class="progress-fill poupanca"
                        [style.width.%]="minPct(rel.regra_50_30_20.reserva_poupanca_pct)"
                      ></div>
                      <div class="meta-marker" style="left: 20%" title="Meta 20%"></div>
                    </div>
                  </div>
                </div>

                <div class="composicao-box">
                  <h3>Resumo Rápido: Caixa de {{ nomeMesAtual() }} vs. Crédito de {{ nomeMesAtual() }}</h3>
                  <div class="composicao-grid">
                    <div class="comp-pill">
                      <span>Débito / PIX ({{ nomeMesAtual() }})</span>
                      <strong>{{ rel.despesas_debito_pix_total | currency:'BRL' }}</strong>
                    </div>
                    <div class="comp-pill destaque-fatura-ant">
                      <span>Fatura {{ nomeMesAnterior() }} (Paga agora)</span>
                      <strong>{{ rel.fatura_cartao_mes_anterior | currency:'BRL' }}</strong>
                    </div>
                    <div class="comp-pill destaque-cartao">
                      <span>Crédito {{ nomeMesAtual() }} (Paga em {{ nomeProximoMes() }})</span>
                      <strong>{{ rel.despesas_cartao_credito | currency:'BRL' }}</strong>
                    </div>
                  </div>
                </div>
              </div>
            </section>

            <section class="panel cortes-section">
              <div class="panel-header">
                <div>
                  <h2>💡 Recomendações Inteligentes de Corte de Gastos</h2>
                  <p>Plano de ação calculado automaticamente sobre os seus gastos</p>
                </div>
                <div class="economia-potencial-badge">
                  <span>Potencial de Economia Identificado:</span>
                  <strong>
                    {{ rel.potencial_economia_mensal | currency:'BRL' }}/mês ({{ rel.potencial_economia_anual | currency:'BRL' }}/ano)
                  </strong>
                </div>
              </div>

              <div class="sugestoes-grid">
                @for (s of rel.sugestoes_corte; track s.titulo) {
                  <article class="sugestao-card" [attr.data-severidade]="s.severidade">
                    <div class="sugestao-top">
                      <span class="sev-badge" [attr.data-severidade]="s.severidade">
                        Prioridade {{ s.severidade }}
                      </span>
                      <span class="alvo-tag">{{ s.categoria_alvo }}</span>
                    </div>
                    <h3>{{ s.titulo }}</h3>
                    <p>{{ s.descricao }}</p>

                    <div class="metas-comparativo">
                      <div>
                        <small>Gasto Atual</small>
                        <strong>{{ s.gasto_atual | currency:'BRL' }}</strong>
                      </div>
                      <div class="seta">➔</div>
                      <div>
                        <small>Teto Sugerido</small>
                        <strong class="meta-verde">{{ s.meta_sugerida | currency:'BRL' }}</strong>
                      </div>
                    </div>

                    <div class="economia-footer">
                      <span>
                        Economia: <b>{{ s.economia_mensal_estimada | currency:'BRL' }}/mês</b>
                      </span>
                      <span class="anual-tag">
                        +{{ s.economia_anual_estimada | currency:'BRL' }} em 1 ano
                      </span>
                    </div>
                  </article>
                } @empty {
                  <p class="empty-state">
                    Adicione lançamentos no mês para receber recomendações personalizadas de corte.
                  </p>
                }
              </div>
            </section>
          }

          <!-- ================= PÁGINA 2: GASTO MENSAL (GERAL / CAIXA: DÉBITO/PIX + FATURA MÊS ANTERIOR) ================= -->
          @if (abaAtiva() === 'gasto_mensal' && relatorio(); as rel) {
            <!-- Banner Explicativo do Regime de Caixa -->
            <section class="context-highlight-banner caixa-theme">
              <div class="chb-left">
                <span class="chb-icon">🏦</span>
                <div>
                  <h3>
                    Gasto Mensal de {{ nomeMesAtual() }}/{{ anoSelecionado() }} (Débito/PIX + Fatura de {{ nomeMesAnterior() }})
                  </h3>
                  <p>
                    Esta página mostra o dinheiro que realmente saiu da sua conta em <b>{{ nomeMesAtual() }}</b>: todas as compras e contas pagas no <b>Débito / PIX</b> em {{ nomeMesAtual() }} ({{ rel.despesas_debito_pix_total | currency:'BRL' }}) somadas ao valor consolidado da <b>Fatura do Cartão de {{ nomeMesAnterior() }}/{{ rel.ano_anterior }}</b> ({{ rel.fatura_cartao_mes_anterior | currency:'BRL' }}) paga neste mês.
                  </p>
                </div>
              </div>
              <div class="chb-actions">
                <button
                  type="button"
                  class="btn-outline-sm"
                  (click)="irParaFaturaDeMes(rel.mes_anterior, rel.ano_anterior)"
                >
                  🔍 Ver Compras no Crédito de {{ nomeMesAnterior() }} ➔
                </button>
                <button
                  type="button"
                  class="btn-outline-sm"
                  (click)="painelCsvAberto.set(!painelCsvAberto())"
                >
                  {{ painelCsvAberto() ? '🔼 Ocultar Importador CSV' : '📥 Importar Extrato CSV' }}
                </button>
              </div>
            </section>

            <!-- KPIs do Gasto Mensal (Caixa) -->
            <section class="kpi-grid">
              <div class="kpi-card receita">
                <div class="kpi-header">
                  <span>Receitas em {{ nomeMesAtual() }}</span>
                  <span class="badge-icon">💰</span>
                </div>
                <strong>{{ rel.total_receitas | currency:'BRL' }}</strong>
                <small>Salário Líquido + Entradas em conta</small>
              </div>

              <div class="kpi-card saldo">
                <div class="kpi-header">
                  <span>Compras & Contas no Débito / PIX ({{ nomeMesAtual() }})</span>
                  <span class="badge-icon">🏦</span>
                </div>
                <strong>{{ rel.despesas_debito_pix_total | currency:'BRL' }}</strong>
                <small>
                  Fixas: {{ rel.despesas_fixas | currency:'BRL' }} | Variáveis: {{ rel.despesas_variaveis_vista | currency:'BRL' }}
                </small>
              </div>

              <div class="kpi-card fatura-anterior">
                <div class="kpi-header">
                  <span>Fatura de {{ nomeMesAnterior() }} (Paga em {{ nomeMesAtual() }})</span>
                  <span class="badge-icon">🧾</span>
                </div>
                <strong>{{ rel.fatura_cartao_mes_anterior | currency:'BRL' }}</strong>
                <div class="kpi-card-footer-link">
                  <small>Valor fechado da fatura do mês anterior</small>
                  <button
                    type="button"
                    class="btn-link-xs"
                    (click)="irParaFaturaDeMes(rel.mes_anterior, rel.ano_anterior)"
                  >
                    Abrir fatura de {{ nomeMesAnterior() }} ➔
                  </button>
                </div>
              </div>

              <div class="kpi-card despesa">
                <div class="kpi-header">
                  <span>Total Gasto em {{ nomeMesAtual() }} (Caixa)</span>
                  <span class="badge-icon">💸</span>
                </div>
                <strong>{{ rel.total_gasto_mensal_caixa | currency:'BRL' }}</strong>
                <small>Débito/PIX de {{ nomeMesAtual() }} + Fatura de {{ nomeMesAnterior() }}</small>
              </div>

              <div class="kpi-card poupanca">
                <div class="kpi-header">
                  <span>Saldo Final de {{ nomeMesAtual() }}</span>
                  <span class="badge-icon">🎯</span>
                </div>
                <strong [class.negativo]="rel.saldo_mensal_caixa < 0">
                  {{ rel.saldo_mensal_caixa | currency:'BRL' }}
                </strong>
                <small>Receitas − Total Gasto em {{ nomeMesAtual() }} ({{ rel.taxa_poupanca_caixa_pct }}%)</small>
              </div>
            </section>

            <!-- Importador quando aberto -->
            @if (painelCsvAberto()) {
              <ng-container *ngTemplateOutlet="importadorCsvPdfTemplate"></ng-container>
            }

            <!-- Gráfico de Categorias do Gasto Mensal (Recolhível/Expansível) -->
            <section class="panel">
              <div class="panel-header">
                <div>
                  <h2>Resumo por Categoria do Gasto Mensal ({{ nomeMesAtual() }}/{{ anoSelecionado() }})</h2>
                  <p>
                    Veja quanto cada categoria consumiu no mês e o peso da fatura de {{ nomeMesAnterior() }} paga em {{ nomeMesAtual() }}
                  </p>
                </div>
                <button
                  type="button"
                  class="btn-outline-sm"
                  (click)="expandirFaturaNoGraficoCaixa.set(!expandirFaturaNoGraficoCaixa())"
                >
                  {{
                    expandirFaturaNoGraficoCaixa()
                      ? '📦 Mostrar Fatura de ' + nomeMesAnterior() + ' Resumida em 1 Linha'
                      : '🔍 Detalhar Categorias Internas da Fatura de ' + nomeMesAnterior()
                  }}
                </button>
              </div>

              @if (categoriasCaixaAtivas().length > 0) {
                <div class="donut-layout">
                  <div class="donut-wrapper">
                    <svg viewBox="0 0 42 42" class="donut-svg">
                      <circle cx="21" cy="21" r="15.91549430918954" fill="transparent" stroke="#f1f5f9" stroke-width="6"></circle>
                      @for (fatia of fatiasDonutCaixa(); track fatia.item.categoria_id) {
                        <circle
                          cx="21"
                          cy="21"
                          r="15.91549430918954"
                          fill="transparent"
                          [attr.stroke]="fatia.item.cor"
                          stroke-width="6"
                          [attr.stroke-dasharray]="fatia.dashArray"
                          [attr.stroke-dashoffset]="fatia.dashOffset"
                        ></circle>
                      }
                    </svg>
                    <div class="donut-center">
                      <span>Total {{ nomeMesAtual() }}</span>
                      <strong>{{ rel.total_gasto_mensal_caixa | currency:'BRL' }}</strong>
                    </div>
                  </div>

                  <div class="category-legend">
                    @for (cat of categoriasCaixaAtivas(); track cat.categoria_id) {
                      <div class="legend-item">
                        <div class="legend-label">
                          <span class="color-dot" [style.background]="cat.cor"></span>
                          <span class="cat-icon">{{ cat.icone }}</span>
                          <div>
                            <strong>{{ cat.categoria_nome }}</strong>
                            <small>{{ cat.quantidade_lancamentos }} lançamento(s)</small>
                          </div>
                        </div>
                        <div class="legend-values">
                          <strong>{{ cat.total | currency:'BRL' }}</strong>
                          <div class="mini-bar-track">
                            <div class="mini-bar-fill" [style.width.%]="cat.percentual_despesas" [style.background]="cat.cor"></div>
                          </div>
                          <small>{{ cat.percentual_despesas }}% do gasto mensal ({{ cat.percentual_receitas }}% da renda)</small>
                        </div>
                      </div>
                    }
                  </div>
                </div>
              } @else {
                <p class="empty-state">Nenhuma despesa registrada no gasto mensal de {{ nomeMesAtual() }}.</p>
              }
            </section>

            <!-- Formulário + Tabela de Gasto Mensal (Débito/PIX + Linha Consolidada da Fatura do Mês Anterior) -->
            <div class="two-col-layout">
              <div class="panel">
                <h2>
                  {{
                    transacaoEmEdicaoId()
                      ? '✏️ Editando Lançamento #' + transacaoEmEdicaoId()
                      : '➕ Novo Lançamento em Conta (Débito / PIX / Receita)'
                  }}
                </h2>
                <p class="sub-text">
                  Registre contas fixas, compras no Débito/PIX ou receitas de <b>{{ nomeMesAtual() }}/{{ anoSelecionado() }}</b>.
                </p>

                <ng-container *ngTemplateOutlet="formularioLancamentoTemplate"></ng-container>
              </div>

              <div class="panel">
                <div class="panel-header">
                  <div>
                    <h2>Extrato do Gasto Mensal ({{ nomeMesAtual() }}/{{ anoSelecionado() }})</h2>
                    <p>
                      Fatura fechada de <b>{{ nomeMesAnterior() }}</b> consolidada + lançamentos no <b>Débito / PIX</b> de <b>{{ nomeMesAtual() }}</b>
                    </p>
                  </div>

                  <div class="filter-bar">
                    <input
                      type="text"
                      class="search-input-sm"
                      placeholder="🔍 Buscar descrição..."
                      [ngModel]="buscaTexto()"
                      (ngModelChange)="buscaTexto.set($event)"
                    />
                    <select
                      [ngModel]="filtroTipo()"
                      (ngModelChange)="filtroTipo.set($event)"
                    >
                      <option value="">Todos os Tipos</option>
                      <option value="RECEITA">Apenas Receitas</option>
                      <option value="DESPESA_FIXA">Gastos Fixos</option>
                      <option value="DESPESA_VARIAVEL">Gastos Variáveis</option>
                    </select>

                    <select
                      [ngModel]="filtroCategoriaId()"
                      (ngModelChange)="filtroCategoriaId.set($event)"
                    >
                      <option [ngValue]="null">Todas as Categorias</option>
                      @for (c of categorias(); track c.id) {
                        <option [ngValue]="c.id">{{ c.icone }} {{ c.nome }}</option>
                      }
                    </select>
                  </div>
                </div>

                <div class="table-responsive">
                  <table class="data-table">
                    <thead>
                      <tr>
                        <th>Data</th>
                        <th>Descrição & Origem</th>
                        <th>Categoria</th>
                        <th>Meio / Impacto</th>
                        <th class="text-right">Valor</th>
                        <th class="text-right">Ações</th>
                      </tr>
                    </thead>
                    <tbody>
                      <!-- LINHA(S) CONSOLIDADA(S) DA FATURA DO MÊS ANTERIOR PAGA NESTE MÊS -->
                      @if (filtroTipo() !== 'RECEITA' && !filtroCategoriaId()) {
                        @for (fatAnt of rel.faturas_mes_anterior_detalhe; track fatAnt.cartao_id) {
                          <tr class="fatura-consolidada-row">
                            <td>
                              <strong>{{ fatAnt.data_vencimento_no_mes | date:'dd/MM/yyyy' }}</strong>
                              <small class="block-muted">Venc. Fatura</small>
                            </td>
                            <td>
                              <strong>
                                💳 Fatura {{ fatAnt.cartao_nome }} — Ref. {{ obterNomeMes(fatAnt.mes_referencia) }}/{{ fatAnt.ano_referencia }}
                              </strong>
                              <div class="origin-badges">
                                <span class="auto-tag fatura-tag">
                                  📦 Consolidado ({{ fatAnt.quantidade_lancamentos }} compra(s) no crédito em {{ obterNomeMes(fatAnt.mes_referencia) }})
                                </span>
                                <span class="auto-tag variavel-tag">
                                  Paga em {{ nomeMesAtual() }}/{{ anoSelecionado() }}
                                </span>
                              </div>
                            </td>
                            <td>
                              <span class="cat-pill fatura-pill">
                                💳 Fatura {{ obterNomeMes(fatAnt.mes_referencia) }}
                              </span>
                            </td>
                            <td>
                              <span class="impact-badge fatura">
                                🧾 Fatura Mês Anterior
                              </span>
                            </td>
                            <td class="text-right valor-cell despesa-text">
                              - {{ fatAnt.valor_fatura | currency:'BRL' }}
                            </td>
                            <td class="text-right actions-cell">
                              <button
                                type="button"
                                class="btn-edit-xs"
                                (click)="irParaFaturaDeMes(fatAnt.mes_referencia, fatAnt.ano_referencia)"
                                title="Ver todas as compras que compõem esta fatura"
                              >
                                🔍 Ver compras de {{ obterNomeMes(fatAnt.mes_referencia) }} ➔
                              </button>
                            </td>
                          </tr>
                        }
                      }

                      <!-- LANÇAMENTOS NO DÉBITO / PIX E RECEITAS DO MÊS ATUAL -->
                      @for (t of transacoesCaixaFiltradas(); track t.id) {
                        <tr [class.row-editing]="transacaoEmEdicaoId() === t.id">
                          <td>{{ t.data_competencia | date:'dd/MM/yyyy' }}</td>
                          <td>
                            <strong>{{ t.descricao }}</strong>
                            <div class="origin-badges">
                              @if (t.tipo === 'DESPESA_FIXA' && !t.origem_emprestimo_id) {
                                <span class="auto-tag recorrente">🏠 Gasto Fixo Mensal</span>
                              } @else if (t.tipo === 'DESPESA_VARIAVEL') {
                                <span class="auto-tag variavel-tag">💸 Gasto Variável</span>
                              } @else if (t.tipo === 'RECEITA') {
                                <span class="auto-tag recorrente">💰 Receita</span>
                              }

                              @if (t.origem_emprestimo_id) {
                                <span class="auto-tag emprestimo">
                                  🏦 Empréstimo ({{ t.parcela_atual }}/{{ t.total_parcelas }})
                                </span>
                              }
                              @if (t.grupo_parcelamento) {
                                <span class="auto-tag parcelado">
                                  🗓️ Parcelado ({{ t.parcela_atual }}/{{ t.total_parcelas }})
                                </span>
                              }
                            </div>
                          </td>
                          <td>
                            <span class="cat-pill">
                              {{ t.categoria?.icone || '📁' }} {{ t.categoria?.nome }}
                            </span>
                          </td>
                          <td>
                            <span class="impact-badge banco">🏦 Débito / PIX</span>
                          </td>
                          <td
                            class="text-right valor-cell"
                            [class.receita-text]="t.tipo === 'RECEITA'"
                            [class.despesa-text]="t.tipo !== 'RECEITA'"
                          >
                            {{ t.tipo === 'RECEITA' ? '+' : '-' }}
                            {{ t.valor | currency:'BRL' }}
                          </td>
                          <td class="text-right actions-cell">
                            <button
                              class="btn-edit-xs"
                              (click)="iniciarEdicaoTransacao(t)"
                              title="Editar lançamento"
                            >
                              ✏️ Editar
                            </button>
                            @if (t.grupo_parcelamento || t.origem_recorrente_id) {
                              <button
                                class="btn-danger-xs"
                                (click)="excluirTransacao(t.id, true)"
                                [title]="
                                  t.origem_recorrente_id
                                    ? 'Excluir gasto fixo de todos os meses'
                                    : 'Excluir todas as parcelas desta compra'
                                "
                              >
                                🗑️ {{ t.origem_recorrente_id ? 'Excluir Fixo' : 'Todas' }}
                              </button>
                            }
                            <button
                              class="btn-delete"
                              (click)="excluirTransacao(t.id, false)"
                              title="Excluir lançamento apenas deste mês"
                            >
                              🗑️
                            </button>
                          </td>
                        </tr>
                      } @empty {
                        <tr>
                          <td colspan="6" class="empty-state">
                            Nenhum lançamento em Débito / PIX encontrado para os filtros selecionados em {{ nomeMesAtual() }}/{{ anoSelecionado() }}.
                          </td>
                        </tr>
                      }
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          }

          <!-- ================= PÁGINA 3: COMPRAS NO CRÉDITO (DETALHAMENTO DO MÊS) ================= -->
          @if (abaAtiva() === 'credito' && relatorio(); as rel) {
            <!-- Banner Contextual de Competência do Cartão -->
            <section class="context-highlight-banner credito-theme">
              <div class="chb-left">
                <span class="chb-icon">💳</span>
                <div>
                  <h3>
                    Compras no Crédito de {{ nomeMesAtual() }}/{{ anoSelecionado() }} — Fatura Paga em {{ nomeProximoMes() }}/{{ rel.proximo_ano }}
                  </h3>
                  <p>
                    Aqui estão <b>todas as compras passadas no cartão de crédito em {{ nomeMesAtual() }}</b> (à vista, assinaturas e parcelas do mês). O valor total acumulado de <b>{{ rel.despesas_cartao_credito | currency:'BRL' }}</b> entra resumido no <b>Gasto Mensal de {{ nomeProximoMes() }}/{{ rel.proximo_ano }}</b>.
                  </p>
                </div>
              </div>
              <div class="chb-actions">
                <button
                  type="button"
                  class="btn-outline-sm"
                  (click)="irParaGastoMensalDeMes(rel.proximo_mes, rel.proximo_ano)"
                >
                  🏦 Ver Gasto Mensal de {{ nomeProximoMes() }} (onde esta fatura é paga) ➔
                </button>
                <button
                  type="button"
                  class="btn-outline-sm"
                  (click)="painelCsvAberto.set(!painelCsvAberto())"
                >
                  {{ painelCsvAberto() ? '🔼 Ocultar Importador PDF/CSV' : '📕 Importar Fatura Fechada (PDF)' }}
                </button>
              </div>
            </section>

            <!-- KPIs Exclusivos de Crédito do Mês -->
            <section class="kpi-grid">
              <div class="kpi-card cartao">
                <div class="kpi-header">
                  <span>Total Compras no Crédito ({{ nomeMesAtual() }})</span>
                  <span class="badge-icon">💳</span>
                </div>
                <strong>{{ rel.despesas_cartao_credito | currency:'BRL' }}</strong>
                <small>{{ rel.quantidade_compras_credito }} lançamento(s) • Paga em {{ nomeProximoMes() }}/{{ rel.proximo_ano }}</small>
              </div>

              <div class="kpi-card saldo">
                <div class="kpi-header">
                  <span>Assinaturas & Fixos no Cartão</span>
                  <span class="badge-icon">🔄</span>
                </div>
                <strong>{{ rel.despesas_cartao_fixas | currency:'BRL' }}</strong>
                <small>Recorrências automáticas cobradas no cartão</small>
              </div>

              <div class="kpi-card poupanca">
                <div class="kpi-header">
                  <span>Compras à Vista vs. Parceladas ({{ nomeMesAtual() }})</span>
                  <span class="badge-icon">🛍️</span>
                </div>
                <strong>{{ (+rel.despesas_cartao_variaveis_vista + +rel.despesas_cartao_parceladas) | currency:'BRL' }}</strong>
                <small>
                  À vista (1x): {{ rel.despesas_cartao_variaveis_vista | currency:'BRL' }} | Parcelado: {{ rel.despesas_cartao_parceladas | currency:'BRL' }}
                </small>
              </div>

              <div class="kpi-card despesa">
                <div class="kpi-header">
                  <span>Termômetro da Fatura vs. Renda</span>
                  <span class="badge-icon">🌡️</span>
                </div>
                <strong [class.negativo]="rel.comprometimento_renda_cartao_pct > 35">
                  {{ rel.comprometimento_renda_cartao_pct }}% da renda
                </strong>
                <div class="mini-bar-track">
                  <div
                    class="mini-bar-fill"
                    [style.width.%]="minPct(rel.comprometimento_renda_cartao_pct)"
                    [style.background]="rel.comprometimento_renda_cartao_pct > 35 ? '#ef4444' : '#f59e0b'"
                  ></div>
                </div>
                <small>
                  Limite disponível: <b>{{ (rel.limite_total_cartoes - rel.despesas_cartao_credito) | currency:'BRL' }}</b> de {{ rel.limite_total_cartoes | currency:'BRL' }}
                </small>
              </div>
            </section>

            <!-- Importador quando aberto -->
            @if (painelCsvAberto()) {
              <ng-container *ngTemplateOutlet="importadorCsvPdfTemplate"></ng-container>
            }

            <!-- Gráfico de Categorias Exclusivo das Compras no Crédito do Mês -->
            <section class="panel">
              <div class="panel-header">
                <div>
                  <h2>Categorias das Compras no Crédito em {{ nomeMesAtual() }}/{{ anoSelecionado() }}</h2>
                  <p>Onde você mais utilizou o cartão de crédito neste mês</p>
                </div>
              </div>

              @if (rel.gastos_por_categoria_credito.length > 0) {
                <div class="donut-layout">
                  <div class="donut-wrapper">
                    <svg viewBox="0 0 42 42" class="donut-svg">
                      <circle cx="21" cy="21" r="15.91549430918954" fill="transparent" stroke="#f1f5f9" stroke-width="6"></circle>
                      @for (fatia of fatiasDonutCredito(); track fatia.item.categoria_id) {
                        <circle
                          cx="21"
                          cy="21"
                          r="15.91549430918954"
                          fill="transparent"
                          [attr.stroke]="fatia.item.cor"
                          stroke-width="6"
                          [attr.stroke-dasharray]="fatia.dashArray"
                          [attr.stroke-dashoffset]="fatia.dashOffset"
                        ></circle>
                      }
                    </svg>
                    <div class="donut-center">
                      <span>Fatura {{ nomeMesAtual() }}</span>
                      <strong>{{ rel.despesas_cartao_credito | currency:'BRL' }}</strong>
                    </div>
                  </div>

                  <div class="category-legend">
                    @for (cat of rel.gastos_por_categoria_credito; track cat.categoria_id) {
                      <div class="legend-item">
                        <div class="legend-label">
                          <span class="color-dot" [style.background]="cat.cor"></span>
                          <span class="cat-icon">{{ cat.icone }}</span>
                          <div>
                            <strong>{{ cat.categoria_nome }}</strong>
                            <small>{{ cat.quantidade_lancamentos }} compra(s) no crédito</small>
                          </div>
                        </div>
                        <div class="legend-values">
                          <strong>{{ cat.total | currency:'BRL' }}</strong>
                          <div class="mini-bar-track">
                            <div class="mini-bar-fill" [style.width.%]="cat.percentual_despesas" [style.background]="cat.cor"></div>
                          </div>
                          <small>{{ cat.percentual_despesas }}% da fatura ({{ cat.percentual_receitas }}% da renda)</small>
                        </div>
                      </div>
                    }
                  </div>
                </div>
              } @else {
                <p class="empty-state">
                  Nenhuma compra no cartão de crédito registrada em {{ nomeMesAtual() }}/{{ anoSelecionado() }}.
                </p>
              }
            </section>

            <!-- Formulário de Compra no Crédito + Tabela Detalhada de Compras no Crédito do Mês -->
            <div class="two-col-layout">
              <div class="panel">
                <h2>
                  {{
                    transacaoEmEdicaoId()
                      ? '✏️ Editando Compra no Crédito #' + transacaoEmEdicaoId()
                      : '💳 Nova Compra no Cartão de Crédito'
                  }}
                </h2>
                <p class="sub-text">
                  Cadastre compras à vista no crédito, parceladas ou assinaturas mensais no cartão para <b>{{ nomeMesAtual() }}/{{ anoSelecionado() }}</b>.
                </p>

                <ng-container *ngTemplateOutlet="formularioLancamentoTemplate"></ng-container>
              </div>

              <div class="panel">
                <div class="panel-header">
                  <div>
                    <h2>Detalhamento das Compras no Crédito ({{ nomeMesAtual() }}/{{ anoSelecionado() }})</h2>
                    <p>
                      Exibindo {{ transacoesCreditoFiltradas().length }} compra(s) no crédito • Total filtrado:
                      <b>{{ totalCreditoFiltrado() | currency:'BRL' }}</b>
                    </p>
                  </div>

                  <div class="filter-bar">
                    <input
                      type="text"
                      class="search-input-sm"
                      placeholder="🔍 Buscar estabelecimento..."
                      [ngModel]="buscaTexto()"
                      (ngModelChange)="buscaTexto.set($event)"
                    />

                    @if (cartoes().length > 1) {
                      <select
                        [ngModel]="filtroCartaoId()"
                        (ngModelChange)="filtroCartaoId.set($event)"
                      >
                        <option [ngValue]="null">Todos os Cartões</option>
                        @for (cartao of cartoes(); track cartao.id) {
                          <option [ngValue]="cartao.id">💳 {{ cartao.nome }}</option>
                        }
                      </select>
                    }

                    <select
                      [ngModel]="filtroModalidadeCredito()"
                      (ngModelChange)="filtroModalidadeCredito.set($event)"
                    >
                      <option value="TODAS">Todas as Modalidades</option>
                      <option value="ASSINATURAS">🔄 Assinaturas / Fixos no Cartão</option>
                      <option value="AVISTA">🛍️ Compras à Vista (1x)</option>
                      <option value="PARCELADAS">🗓️ Compras Parceladas (2x+)</option>
                    </select>

                    <select
                      [ngModel]="filtroCategoriaId()"
                      (ngModelChange)="filtroCategoriaId.set($event)"
                    >
                      <option [ngValue]="null">Todas as Categorias</option>
                      @for (c of categorias(); track c.id) {
                        <option [ngValue]="c.id">{{ c.icone }} {{ c.nome }}</option>
                      }
                    </select>
                  </div>
                </div>

                <div class="table-responsive">
                  <table class="data-table">
                    <thead>
                      <tr>
                        <th>Data Compra</th>
                        <th>Estabelecimento / Descrição</th>
                        <th>Categoria</th>
                        <th>Cartão & Pagamento</th>
                        <th class="text-right">Valor</th>
                        <th class="text-right">Ações</th>
                      </tr>
                    </thead>
                    <tbody>
                      @for (t of transacoesCreditoFiltradas(); track t.id) {
                        <tr [class.row-editing]="transacaoEmEdicaoId() === t.id">
                          <td>{{ t.data_competencia | date:'dd/MM/yyyy' }}</td>
                          <td>
                            <strong>{{ t.descricao }}</strong>
                            <div class="origin-badges">
                              @if (t.tipo === 'DESPESA_FIXA') {
                                <span class="auto-tag recorrente">🔄 Assinatura / Fixo no Cartão</span>
                              } @else if (t.grupo_parcelamento || (t.total_parcelas && t.total_parcelas > 1)) {
                                <span class="auto-tag parcelado">
                                  🗓️ Parcela {{ t.parcela_atual }}/{{ t.total_parcelas }}
                                </span>
                              } @else {
                                <span class="auto-tag variavel-tag">🛍️ Compra 1x no Crédito</span>
                              }
                            </div>
                          </td>
                          <td>
                            <span class="cat-pill">
                              {{ t.categoria?.icone || '💳' }} {{ t.categoria?.nome }}
                            </span>
                          </td>
                          <td>
                            <span class="impact-badge fatura">
                              💳 {{ obterNomeCartao(t.cartao_credito_id) }}
                            </span>
                            <small class="block-muted">Paga na fatura de {{ nomeProximoMes() }}</small>
                          </td>
                          <td class="text-right valor-cell despesa-text">
                            - {{ t.valor | currency:'BRL' }}
                          </td>
                          <td class="text-right actions-cell">
                            <button
                              class="btn-edit-xs"
                              (click)="iniciarEdicaoTransacao(t)"
                              title="Editar compra no crédito"
                            >
                              ✏️ Editar
                            </button>
                            @if (t.grupo_parcelamento || t.origem_recorrente_id) {
                              <button
                                class="btn-danger-xs"
                                (click)="excluirTransacao(t.id, true)"
                                [title]="
                                  t.origem_recorrente_id
                                    ? 'Excluir assinatura fixa de todos os meses'
                                    : 'Excluir todas as parcelas desta compra'
                                "
                              >
                                🗑️ {{ t.origem_recorrente_id ? 'Excluir Fixo' : 'Todas' }}
                              </button>
                            }
                            <button
                              class="btn-delete"
                              (click)="excluirTransacao(t.id, false)"
                              title="Excluir lançamento apenas desta fatura"
                            >
                              🗑️
                            </button>
                          </td>
                        </tr>
                      } @empty {
                        <tr>
                          <td colspan="6" class="empty-state">
                            Nenhuma compra no cartão de crédito encontrada em {{ nomeMesAtual() }}/{{ anoSelecionado() }} para os filtros selecionados.
                          </td>
                        </tr>
                      }
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          }

          <!-- ================= TEMPLATE COMPARTILHADO: IMPORTADOR CSV / PDF ================= -->
          <ng-template #importadorCsvPdfTemplate>
            <section class="panel csv-import-panel">
              <div class="csv-import-header">
                <div>
                  <h2>📥 Importar Extrato (CSV) ou Fatura Fechada do Cartão (PDF)</h2>
                  <p class="sub-text">
                    Faça upload do <b>Extrato em CSV</b> (compras no débito/PIX) ou da <b>Fatura Fechada em PDF</b> (compras no cartão de crédito). O sistema classifica e evita duplicidades automaticamente!
                  </p>
                </div>
                <button
                  type="button"
                  class="btn-outline"
                  (click)="painelCsvAberto.set(false)"
                >
                  ✖️ Fechar Importador
                </button>
              </div>

              <div class="csv-import-body">
                <div class="csv-controls-grid">
                  <label class="csv-file-drop">
                    <span>📄 Arquivo do Extrato (.csv) ou Fatura Fechada (.pdf)</span>
                    <input
                      type="file"
                      accept=".csv,text/csv,.pdf,application/pdf"
                      (change)="aoSelecionarArquivoCsv($event)"
                    />
                    @if (nomeArquivoCsv()) {
                      <small class="csv-file-selected">
                        ✔️ Arquivo carregado: <b>{{ nomeArquivoCsv() }}</b>
                      </small>
                    } @else {
                      <small class="hint">
                        Suporta Extrato CSV (Débito/PIX) e Fatura Fechada em PDF do Banco Inter (Crédito)
                      </small>
                    }
                  </label>

                  <label>
                    Tipo de Documento
                    <select
                      [ngModel]="modoImportacaoCsv()"
                      (ngModelChange)="modoImportacaoCsv.set($event)"
                    >
                      <option value="AUTO">🤖 Detectar Automaticamente (.csv ou .pdf)</option>
                      <option value="CONTA_CORRENTE">🏦 Extrato Conta Corrente CSV (Débito / PIX)</option>
                      <option value="FATURA_PDF">📕 Fatura Fechada em PDF (Cartão de Crédito)</option>
                      <option value="FATURA_CARTAO">💳 Fatura em CSV (Cartão de Crédito)</option>
                    </select>
                  </label>

                  <label>
                    Cartão para Compras no Crédito
                    <select
                      [ngModel]="cartaoIdImportacaoCsv()"
                      (ngModelChange)="cartaoIdImportacaoCsv.set($event)"
                    >
                      @for (cartao of cartoes(); track cartao.id) {
                        <option [ngValue]="cartao.id">
                          💳 {{ cartao.nome }} (Fecha dia {{ cartao.dia_fechamento }} • Vence dia {{ cartao.dia_vencimento }})
                        </option>
                      }
                    </select>
                  </label>
                </div>

                <div class="csv-rules-row">
                  <label class="csv-rule-check">
                    <input
                      type="checkbox"
                      [ngModel]="regraUltimoDiaCredito()"
                      (ngModelChange)="regraUltimoDiaCredito.set($event)"
                    />
                    <span>
                      📅 <b>Transações de crédito do último dia do mês</b> entram sempre na fatura do mês seguinte
                    </span>
                  </label>

                  <label class="csv-rule-check">
                    <input
                      type="checkbox"
                      [ngModel]="ignorarPagamentoFaturaCsv()"
                      (ngModelChange)="ignorarPagamentoFaturaCsv.set($event)"
                    />
                    <span>
                      🛡️ Ignorar linha <i>"Pagamento Fatura / Pagamento On Line"</i> para não duplicar
                    </span>
                  </label>

                  <label class="csv-rule-check">
                    <input
                      type="checkbox"
                      [ngModel]="ignorarDuplicadosCsv()"
                      (ngModelChange)="ignorarDuplicadosCsv.set($event)"
                    />
                    <span>
                      🔄 Evitar duplicidade com Salário e Gastos Fixos / Parcelas já lançados no mês
                    </span>
                  </label>
                </div>

                <div class="csv-actions-row">
                  <button
                    type="button"
                    class="btn-primary"
                    [disabled]="(!conteudoArquivoCsv() && !conteudoArquivoPdfBase64()) || importandoCsv()"
                    (click)="processarImportacaoCsv()"
                  >
                    {{
                      importandoCsv()
                        ? '⏳ Processando e Lançando...'
                        : '🚀 Processar Arquivo e Lançar Automaticamente'
                    }}
                  </button>

                  @if (resultadoImportacaoCsv(); as resCsv) {
                    <div class="csv-summary-badges">
                      <span class="csv-badge lidas">📋 {{ resCsv.total_linhas_lidas }} lidas</span>
                      <span class="csv-badge importadas">✅ {{ resCsv.total_importados }} lançadas</span>
                      @if (resCsv.total_deslocados_proximo_mes > 0) {
                        <span class="csv-badge deslocadas">
                          ⏭️ {{ resCsv.total_deslocados_proximo_mes }} enviada(s) p/ fatura seguinte
                        </span>
                      }
                      @if (resCsv.total_ignorados > 0) {
                        <span class="csv-badge ignoradas">
                          🛡️ {{ resCsv.total_ignorados }} ignorada(s) (duplicadas/fatura)
                        </span>
                      }
                    </div>
                  }
                </div>

                @if (resultadoImportacaoCsv(); as resCsv) {
                  <div class="csv-result-details">
                    <div class="csv-result-top">
                      <strong>
                        Resumo da Importação (Competências atualizadas: {{ resCsv.meses_afetados.join(', ') || 'Nenhuma nova' }})
                      </strong>
                      <button
                        type="button"
                        class="btn-link"
                        (click)="resultadoImportacaoCsv.set(null)"
                      >
                        Fechar resumo
                      </button>
                    </div>
                    <div class="table-responsive csv-preview-table">
                      <table class="data-table">
                        <thead>
                          <tr>
                            <th>Data Original</th>
                            <th>Competência</th>
                            <th>Descrição Classificada</th>
                            <th>Categoria</th>
                            <th>Meio</th>
                            <th class="text-right">Valor</th>
                            <th>Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          @for (item of resCsv.itens; track item.linha) {
                            <tr>
                              <td>{{ item.data_original | date:'dd/MM/yyyy' }}</td>
                              <td>
                                <strong>{{ item.data_competencia_lancada | date:'dd/MM/yyyy' }}</strong>
                                @if (item.deslocado_proximo_mes) {
                                  <span class="auto-tag parcelado">⏭️ Fatura Seguinte</span>
                                }
                              </td>
                              <td>
                                <strong>{{ item.descricao }}</strong>
                                @if (item.motivo) {
                                  <small class="block-muted">{{ item.motivo }}</small>
                                }
                              </td>
                              <td>{{ item.categoria_nome }}</td>
                              <td>{{ item.meio_pagamento }}</td>
                              <td
                                class="text-right"
                                [class.receita-text]="item.tipo === 'RECEITA'"
                                [class.despesa-text]="item.tipo !== 'RECEITA'"
                              >
                                {{ item.tipo === 'RECEITA' ? '+' : '-' }}
                                {{ item.valor | currency:'BRL' }}
                              </td>
                              <td>
                                @if (item.status === 'IMPORTADO') {
                                  <span class="auto-tag recorrente">✅ Lançado</span>
                                } @else {
                                  <span class="auto-tag variavel-tag">🛡️ Ignorado</span>
                                }
                              </td>
                            </tr>
                          }
                        </tbody>
                      </table>
                    </div>
                  </div>
                }
              </div>
            </section>
          </ng-template>

          <!-- ================= TEMPLATE COMPARTILHADO: FORMULÁRIO DE LANÇAMENTO ================= -->
          <ng-template #formularioLancamentoTemplate>
            <form [formGroup]="formTransacao" (ngSubmit)="salvarTransacao()" class="form-stack">
              <label>
                Descrição do Lançamento
                <input
                  type="text"
                  formControlName="descricao"
                  placeholder="Ex: Aluguel, Supermercado, Notebook, Netflix..."
                />
              </label>

              <div class="form-row">
                <label>
                  Valor (R$)
                  <input
                    type="number"
                    step="0.01"
                    formControlName="valor"
                    placeholder="0.00"
                  />
                </label>
                <label>
                  Data de Competência
                  <input type="date" formControlName="data_competencia" />
                </label>
              </div>

              <label>
                Tipo de Lançamento (Fixo ou Variável)
                <select formControlName="tipo" (change)="aoMudarTipoLancamento()">
                  <option value="DESPESA_VARIAVEL">💸 Despesa Variável (Gasto Pontual ou Parcelado)</option>
                  <option value="DESPESA_FIXA">🏠 Despesa Fixa / Assinatura (Repete Todo Mês)</option>
                  @if (abaAtiva() !== 'credito') {
                    <option value="RECEITA">💰 Receita Extra / Entrada</option>
                  }
                </select>
              </label>

              @if (formTransacao.controls.tipo.value === 'DESPESA_FIXA') {
                <div class="info-banner-fixo">
                  🔄 <b>Gasto Fixo Mensal:</b> Ao salvar como Despesa Fixa, este lançamento será incluído automaticamente neste mês e nos próximos meses!
                </div>
              }

              <label>
                Categoria
                <select formControlName="categoria_id">
                  @for (c of categorias(); track c.id) {
                    <option [ngValue]="c.id">{{ c.icone }} {{ c.nome }}</option>
                  }
                </select>
              </label>

              @if (formTransacao.controls.tipo.value !== 'RECEITA') {
                <div class="payment-method-box">
                  <span class="field-title">Meio de Pagamento</span>
                  <div class="payment-toggle-grid">
                    <button
                      type="button"
                      class="pay-toggle-btn"
                      [class.active]="meioPagamentoSelecionado() === 'DEBITO_PIX'"
                      (click)="selecionarMeioPagamento('DEBITO_PIX')"
                    >
                      🏦 Débito / PIX / Conta
                    </button>
                    <button
                      type="button"
                      class="pay-toggle-btn"
                      [class.active]="meioPagamentoSelecionado() === 'CARTAO_CREDITO'"
                      (click)="selecionarMeioPagamento('CARTAO_CREDITO')"
                    >
                      💳 Cartão de Crédito
                    </button>
                  </div>

                  @if (meioPagamentoSelecionado() === 'CARTAO_CREDITO') {
                    @if (cartoes().length > 0) {
                      <label class="mt-sm">
                        Selecione o Cartão de Crédito ({{ cartoes().length }} disponível(is))
                        <select formControlName="cartao_credito_id">
                          @for (cartao of cartoes(); track cartao.id) {
                            <option [ngValue]="cartao.id">
                              💳 {{ cartao.nome }} (Vence dia {{ cartao.dia_vencimento }})
                            </option>
                          }
                        </select>
                      </label>
                    } @else {
                      <div class="no-card-warning">
                        <span>Você ainda não possui cartões cadastrados.</span>
                        <button
                          type="button"
                          class="btn-outline-sm"
                          (click)="irParaAba('cartoes')"
                        >
                          + Cadastrar Cartão Agora
                        </button>
                      </div>
                    }
                  }
                </div>

                @if (!transacaoEmEdicaoId() && formTransacao.controls.tipo.value === 'DESPESA_VARIAVEL') {
                  <div class="parcelamento-box">
                    <div class="form-row">
                      <label>
                        Total de Parcelas
                        <input
                          type="number"
                          min="1"
                          max="120"
                          formControlName="total_parcelas"
                        />
                        <small class="hint">1 = À vista | 2+ = Parcelado</small>
                      </label>

                      @if ((formTransacao.controls.total_parcelas.value || 1) > 1) {
                        <label>
                          Parcela Atual
                          <input
                            type="number"
                            min="1"
                            [max]="formTransacao.controls.total_parcelas.value || 120"
                            formControlName="parcela_inicial"
                          />
                          <small class="hint">1 = inicia na 1ª parcela</small>
                        </label>
                      }
                    </div>

                    @if ((formTransacao.controls.total_parcelas.value || 1) > 1) {
                      <div class="parcelamento-preview">
                        ✨ Serão geradas automaticamente
                        <b>
                          {{
                            (formTransacao.controls.total_parcelas.value || 1) -
                              (formTransacao.controls.parcela_inicial.value || 1) +
                              1
                          }}
                          parcela(s)
                        </b>
                        no mês atual e nos meses seguintes.
                      </div>
                    }
                  </div>
                }
              }

              <div class="form-buttons">
                <button
                  type="submit"
                  class="btn-primary"
                  [disabled]="
                    formTransacao.invalid ||
                    (meioPagamentoSelecionado() === 'CARTAO_CREDITO' && !formTransacao.controls.cartao_credito_id.value)
                  "
                >
                  {{ transacaoEmEdicaoId() ? '💾 Salvar Alterações' : 'Registrar Lançamento' }}
                </button>
                @if (transacaoEmEdicaoId()) {
                  <button
                    type="button"
                    class="btn-outline"
                    (click)="cancelarEdicaoTransacao()"
                  >
                    Cancelar Edição
                  </button>
                }
              </div>
            </form>

            <hr class="divider" />

            <h3>Criar Nova Categoria</h3>
            <form [formGroup]="formCategoria" (ngSubmit)="salvarCategoria()" class="inline-form">
              <input
                type="text"
                formControlName="icone"
                placeholder="🍕"
                class="input-icone"
                title="Ícone da categoria"
              />
              <input
                type="text"
                formControlName="nome"
                placeholder="Nome da nova categoria..."
              />
              <button
                type="submit"
                class="btn-outline"
                [disabled]="formCategoria.invalid"
              >
                + Criar
              </button>
            </form>
          </ng-template>

          <!-- ================= PÁGINA 4: MINHA RENDA (FIXA & VARIÁVEL) ================= -->
          @if (abaAtiva() === 'renda') {
            <div class="two-col-layout">
              <div class="panel">
                <h2>
                  {{ rendaEmEdicaoId() ? '✏️ Editando Fonte de Renda #' + rendaEmEdicaoId() : '➕ Adicionar Fonte de Renda' }}
                </h2>
                <p class="sub-text">
                  Fontes de renda do tipo <b>Fixa</b> são lançadas automaticamente todo mês nas suas receitas mensais. Rendas <b>Variáveis</b> servem como referência de planejamento.
                </p>

                <form [formGroup]="formRenda" (ngSubmit)="salvarRenda()" class="form-stack">
                  <label>
                    Descrição da Renda
                    <input
                      type="text"
                      formControlName="descricao"
                      placeholder="Ex: Salário Líquido, Aluguel Recebido, Consultoria..."
                    />
                  </label>

                  <div class="form-row">
                    <label>
                      Valor Mensal (R$)
                      <input type="number" step="0.01" formControlName="valor" placeholder="0.00" />
                    </label>
                    <label>
                      Dia de Recebimento
                      <input type="number" min="1" max="31" formControlName="dia_recebimento" />
                    </label>
                  </div>

                  <div class="form-row">
                    <label>
                      Modalidade da Renda
                      <select formControlName="tipo">
                        <option value="FIXA">💰 Renda Fixa (Entra automaticamente na receita do mês)</option>
                        <option value="VARIAVEL">📊 Renda Variável (Estimativa informativa)</option>
                      </select>
                    </label>
                    <label>
                      Data de Início
                      <input type="date" formControlName="data_inicio" />
                    </label>
                  </div>

                  <label class="checkbox-consignado-box">
                    <input type="checkbox" formControlName="ativo" />
                    <div>
                      <strong>✅ Fonte de Renda Ativa</strong>
                      <small>
                        Desmarque caso esta fonte de renda esteja temporariamente suspensa.
                      </small>
                    </div>
                  </label>

                  <div class="form-buttons">
                    <button type="submit" class="btn-primary" [disabled]="formRenda.invalid">
                      {{ rendaEmEdicaoId() ? '💾 Salvar Alterações' : '+ Cadastrar Fonte de Renda' }}
                    </button>
                    @if (rendaEmEdicaoId()) {
                      <button type="button" class="btn-outline" (click)="cancelarEdicaoRenda()">
                        Cancelar
                      </button>
                    }
                  </div>
                </form>
              </div>

              <div class="panel">
                <h2>Minhas Fontes de Renda</h2>
                @if (rendaResumo(); as rr) {
                  <div class="kpi-grid mb-md">
                    <div class="kpi-card receita">
                      <div class="kpi-header">
                        <span>Renda Fixa Mensal</span>
                        <span class="badge-icon">💰</span>
                      </div>
                      <strong>{{ rr.total_renda_fixa_mensal | currency:'BRL' }}</strong>
                      <small>{{ rr.quantidade_fixas_ativas }} fonte(s) fixa(s) sincronizada(s) no mês</small>
                    </div>
                    <div class="kpi-card saldo">
                      <div class="kpi-header">
                        <span>Renda Variável Estimada</span>
                        <span class="badge-icon">📊</span>
                      </div>
                      <strong>{{ rr.total_renda_variavel_estimada | currency:'BRL' }}</strong>
                      <small>{{ rr.quantidade_variaveis_ativas }} fonte(s) variável(is) informativa(s)</small>
                    </div>
                  </div>

                  <div class="cards-stack">
                    @for (r of rr.rendas; track r.id) {
                      <div class="credit-card-box" [class.row-editing]="rendaEmEdicaoId() === r.id">
                        <div class="cc-header">
                          <div>
                            <h3>
                              {{ r.tipo === 'FIXA' ? '💰' : '📊' }} {{ r.descricao }}
                            </h3>
                            <small>
                              Dia {{ r.dia_recebimento }} de cada mês • Desde {{ r.data_inicio | date:'MM/yyyy' }}
                            </small>
                            <div class="origin-badges mt-xs">
                              @if (r.tipo === 'FIXA' && r.ativo) {
                                <span class="auto-tag recorrente">
                                  🔄 Sincronizada automaticamente na Receita Mensal
                                </span>
                              } @else if (r.tipo === 'VARIAVEL') {
                                <span class="auto-tag variavel-tag">
                                  📌 Variável (Informativa — lance manualmente quando receber)
                                </span>
                              } @else {
                                <span class="auto-tag">⏸️ Inativa</span>
                              }
                            </div>
                          </div>
                          <div class="cc-actions-right">
                            <div class="cc-limit">
                              <span>{{ r.tipo === 'FIXA' ? 'Valor Fixo' : 'Valor Estimado' }}</span>
                              <strong class="positivo">{{ r.valor | currency:'BRL' }}</strong>
                            </div>
                            <button type="button" class="btn-edit-xs" (click)="iniciarEdicaoRenda(r)">
                              ✏️ Editar
                            </button>
                            <button type="button" class="btn-danger-sm" (click)="excluirRenda(r.id)">
                              🗑️ Excluir
                            </button>
                          </div>
                        </div>
                      </div>
                    } @empty {
                      <p class="empty-state">Nenhuma fonte de renda cadastrada ainda.</p>
                    }
                  </div>
                }
              </div>
            </div>
          }

          <!-- ================= PÁGINA 5: CARTÕES DE CRÉDITO (CADASTRO) ================= -->
          @if (abaAtiva() === 'cartoes') {
            <div class="two-col-layout">
              <div class="panel">
                <h2>
                  {{ cartaoEmEdicaoId() ? '✏️ Editando Cartão #' + cartaoEmEdicaoId() : 'Novo Cartão de Crédito' }}
                </h2>
                <p class="sub-text">
                  Cadastre seus cartões para acompanhá-los na página de Compras no Crédito.
                </p>

                <form [formGroup]="formCartao" (ngSubmit)="salvarCartao()" class="form-stack">
                  <label>
                    Nome do Cartão
                    <input
                      type="text"
                      formControlName="nome"
                      placeholder="Ex: Banco Inter, Nubank Ultravioleta..."
                    />
                  </label>

                  <label>
                    Limite Total (R$)
                    <input type="number" step="0.01" formControlName="limite_total" />
                  </label>

                  <div class="form-row">
                    <label>
                      Dia de Fechamento
                      <input type="number" min="1" max="31" formControlName="dia_fechamento" />
                    </label>
                    <label>
                      Dia de Vencimento
                      <input type="number" min="1" max="31" formControlName="dia_vencimento" />
                    </label>
                  </div>

                  <div class="form-buttons">
                    <button
                      type="submit"
                      class="btn-primary"
                      [disabled]="formCartao.invalid"
                    >
                      {{ cartaoEmEdicaoId() ? '💾 Salvar Alterações' : 'Cadastrar Cartão' }}
                    </button>
                    @if (cartaoEmEdicaoId()) {
                      <button
                        type="button"
                        class="btn-outline"
                        (click)="cancelarEdicaoCartao()"
                      >
                        Cancelar
                      </button>
                    }
                  </div>
                </form>
              </div>

              <div class="panel">
                <h2>Meus Cartões & Histórico de Faturas</h2>
                <p class="sub-text">
                  Clique em qualquer fatura abaixo para abrir o detalhamento de compras daquele mês na página de Crédito.
                </p>

                <div class="cards-stack">
                  @for (cartao of cartoes(); track cartao.id) {
                    <div class="credit-card-box">
                      <div class="cc-header">
                        <div>
                          <h3>💳 {{ cartao.nome }}</h3>
                          <small>
                            Fecha dia {{ cartao.dia_fechamento }} • Vence dia {{ cartao.dia_vencimento }}
                          </small>
                        </div>
                        <div class="cc-actions-right">
                          <div class="cc-limit">
                            <span>Limite Total</span>
                            <strong>{{ cartao.limite_total | currency:'BRL' }}</strong>
                          </div>
                          <button
                            type="button"
                            class="btn-edit-xs"
                            (click)="iniciarEdicaoCartao(cartao)"
                          >
                            ✏️ Editar
                          </button>
                          <button
                            type="button"
                            class="btn-danger-sm"
                            (click)="excluirCartao(cartao)"
                            title="Excluir cartão e todos os gastos vinculados"
                          >
                            🗑️ Excluir Cartão
                          </button>
                        </div>
                      </div>

                      <div class="cc-faturas">
                        @for (f of cartao.faturas; track f.id) {
                          <div class="fatura-row clickable-row" (click)="irParaFaturaDeMes(f.mes_referencia, f.ano_referencia)">
                            <span>
                              Fatura {{ obterNomeMes(f.mes_referencia) }}/{{ f.ano_referencia }} ({{ f.status }})
                            </span>
                            <div class="fatura-row-right">
                              <strong>{{ f.valor_acumulado | currency:'BRL' }}</strong>
                              <span class="btn-link-xs">Ver compras ➔</span>
                            </div>
                          </div>
                        } @empty {
                          <small class="block-muted">Nenhuma fatura movimentada ainda.</small>
                        }
                      </div>
                    </div>
                  } @empty {
                    <p class="empty-state">Nenhum cartão cadastrado.</p>
                  }
                </div>
              </div>
            </div>
          }

          <!-- ================= PÁGINA 6: EMPRÉSTIMOS & SIMULADOR TABELA PRICE ================= -->
          @if (abaAtiva() === 'emprestimos') {
            <div class="two-col-layout">
              <div class="panel">
                <h2>Contratos de Empréstimo / Financiamento</h2>
                <p class="sub-text">
                  As parcelas vigentes de cada empréstimo aparecem <b>automaticamente</b> no extrato do mês atual e dos meses seguintes!
                </p>

                <div class="emprestimos-list">
                  @for (emp of emprestimos(); track emp.id) {
                    <div
                      class="emp-item"
                      [class.selecionado]="emprestimoSelecionado()?.id === emp.id"
                      (click)="emprestimoSelecionadoId.set(emp.id)"
                    >
                      <div class="emp-item-top">
                        <div>
                          <strong>🏦 {{ emp.descricao }}</strong>
                          <small class="block-muted">
                            {{ emp.instituicao }} • Vence todo dia {{ emp.dia_vencimento }} • Contratado em {{ emp.data_contratacao | date:'dd/MM/yyyy' }}
                          </small>
                          <div class="origin-badges">
                            @if (emp.descontado_em_folha) {
                              <span class="auto-tag recorrente">
                                🏛️ Descontado em Folha (Já abatido no Salário Líquido)
                              </span>
                            } @else {
                              <span class="auto-tag emprestimo">
                                📅 Lançado automaticamente no extrato mensal
                              </span>
                            }
                          </div>
                        </div>
                        <div class="emp-top-actions">
                          <span class="emp-badge">
                            Parcela atual: #{{ emp.parcela_atual_numero }} de {{ emp.prazo_total }}
                          </span>
                          <button
                            type="button"
                            class="btn-edit-xs"
                            (click)="iniciarEdicaoEmprestimo(emp, $event)"
                          >
                            ✏️ Editar
                          </button>
                          <button
                            type="button"
                            class="btn-danger-sm"
                            (click)="excluirEmprestimo(emp, $event)"
                            title="Excluir este contrato e suas parcelas automáticas"
                          >
                            🗑️ Excluir
                          </button>
                        </div>
                      </div>

                      <div class="emp-progress-block">
                        <div class="emp-progress-labels">
                          <span>
                            ✅ <b>{{ emp.parcelas_pagas }}</b> pagas ({{ emp.percentual_concluido }}% concluído)
                          </span>
                          <span>
                            ⏳ Faltam <b>{{ emp.parcelas_restantes }}</b> parcelas
                          </span>
                        </div>
                        <div class="progress-track">
                          <div
                            class="progress-fill poupanca"
                            [style.width.%]="minPct(emp.percentual_concluido)"
                          ></div>
                        </div>
                      </div>

                      <div class="emp-metrics">
                        <span>Valor Original: <b>{{ emp.saldo_devedor_inicial | currency:'BRL' }}</b></span>
                        <span>Saldo Devedor Atual: <b>{{ emp.saldo_devedor_atual | currency:'BRL' }}</b></span>
                        <span>Parcela: <b>{{ emp.valor_parcela | currency:'BRL' }}</b></span>
                        <span>Taxa: <b>{{ (emp.taxa_juros_mensal * 100) | number:'1.2-4' }}% a.m.</b></span>
                      </div>

                      <div class="emp-footer-actions">
                        <button
                          type="button"
                          class="btn-outline-sm"
                          [disabled]="emp.parcelas_restantes === 0"
                          (click)="pagarParcelaAtual(emp, $event)"
                        >
                          ✔️ Registrar Pagamento da Parcela #{{ emp.parcela_atual_numero }}
                        </button>
                      </div>
                    </div>
                  } @empty {
                    <p class="empty-state">Nenhum empréstimo cadastrado.</p>
                  }
                </div>

                @if (emprestimoSelecionado(); as empSel) {
                  @if (usuarioLogado()?.plano_atual?.limites?.simulador_amortizacao) {
                    <app-simulador-amortizacao
                      [emprestimoId]="empSel.id"
                      [saldoAtualReferencia]="empSel.saldo_devedor_atual"
                    />
                  } @else {
                    <div class="upgrade-pro-callout mt-sm">
                      <div>
                        <strong>🔒 Simulador de Amortização Price (Exclusivo Plano PRO)</strong>
                        <p class="sub-text">
                          Simule o abatimento de parcelas e a economia exata de juros com aportes extras.
                        </p>
                      </div>
                      <button type="button" class="btn-primary" (click)="mudarPlanoUsuario('PRO')">
                        ⚡ Ativar Plano PRO Gratuitamente
                      </button>
                    </div>
                  }
                }
              </div>

              <div class="panel">
                <h2>
                  {{
                    emprestimoEmEdicaoId()
                      ? '✏️ Editando Empréstimo #' + emprestimoEmEdicaoId()
                      : 'Cadastrar Empréstimo (Novo ou em Andamento)'
                  }}
                </h2>
                <p class="sub-text">
                  Ao salvar ou editar, as parcelas restantes passam a aparecer automaticamente em cada mês!
                </p>

                <form [formGroup]="formEmprestimo" (ngSubmit)="salvarEmprestimo()" class="form-stack">
                  <div class="form-row">
                    <label>
                      Descrição do Contrato
                      <input
                        type="text"
                        formControlName="descricao"
                        placeholder="Ex: Consignado, Financiamento Imobiliário..."
                        (input)="aoDigitarDescricaoEmprestimo()"
                      />
                    </label>
                    <label>
                      Instituição / Banco
                      <input
                        type="text"
                        formControlName="instituicao"
                        placeholder="Ex: BB, Caixa, Itaú..."
                      />
                    </label>
                  </div>

                  <label class="checkbox-consignado-box">
                    <input type="checkbox" formControlName="descontado_em_folha" />
                    <div>
                      <strong>🏛️ Empréstimo Consignado / Descontado em Folha</strong>
                      <small>
                        Marque esta opção se a parcela já vem descontada direto no seu salário líquido, para que ela <b>não seja duplicada</b> no extrato de lançamentos do mês.
                      </small>
                    </div>
                  </label>

                  <div class="form-row">
                    <label>
                      Valor Financiado Original (R$)
                      <input
                        type="number"
                        step="0.01"
                        formControlName="saldo_devedor_inicial"
                        (input)="atualizarPreviaEmprestimo()"
                      />
                    </label>
                    <label>
                      Taxa de Juros Mensal (% a.m.)
                      <input
                        type="number"
                        step="0.01"
                        formControlName="taxa_juros_pct"
                        placeholder="Ex: 1.05 para 1,05% a.m."
                        (input)="atualizarPreviaEmprestimo()"
                      />
                    </label>
                  </div>

                  <div class="form-row">
                    <label>
                      Prazo Total Contratado (Meses)
                      <input
                        type="number"
                        min="1"
                        formControlName="prazo_total"
                        (input)="atualizarPreviaEmprestimo()"
                      />
                    </label>
                    <label>
                      Parcelas Já Pagas (Em Andamento)
                      <input
                        type="number"
                        min="0"
                        formControlName="parcelas_pagas"
                        placeholder="0 se for novo"
                        (input)="atualizarPreviaEmprestimo()"
                      />
                    </label>
                  </div>

                  <div class="form-row">
                    <label>
                      Valor da Parcela Mensal (R$)
                      <input
                        type="number"
                        step="0.01"
                        formControlName="valor_parcela"
                        placeholder="Calculado automaticamente se vazio"
                      />
                    </label>
                    <label>
                      Saldo Devedor Atual (R$)
                      <input
                        type="number"
                        step="0.01"
                        formControlName="saldo_devedor_atual"
                        placeholder="Calculado pela parcela atual"
                      />
                    </label>
                  </div>

                  <div class="form-row">
                    <label>
                      Dia de Vencimento Mensal
                      <input type="number" min="1" max="31" formControlName="dia_vencimento" />
                    </label>
                    <label>
                      Data de Contratação
                      <input type="date" formControlName="data_contratacao" />
                    </label>
                  </div>

                  <div class="ongoing-preview-box">
                    <span>
                      📌 Status de Início: <b>Parcela Atual #{{ previaParcelaAtual() }}</b> de {{ formEmprestimo.controls.prazo_total.value }}
                      (restam <b>{{ previaParcelasRestantes() }}</b> parcelas a pagar).
                    </span>
                    <button
                      type="button"
                      class="btn-link"
                      (click)="recalcularCamposPriceNoFormulario()"
                    >
                      🔄 Recalcular Parcela & Saldo Atual pela Tabela Price
                    </button>
                  </div>

                  <div class="form-buttons">
                    <button
                      type="submit"
                      class="btn-primary"
                      [disabled]="formEmprestimo.invalid"
                    >
                      {{
                        emprestimoEmEdicaoId()
                          ? '💾 Salvar Alterações do Contrato'
                          : 'Salvar Contrato de Empréstimo'
                      }}
                    </button>
                    @if (emprestimoEmEdicaoId()) {
                      <button
                        type="button"
                        class="btn-outline"
                        (click)="cancelarEdicaoEmprestimo()"
                      >
                        Cancelar
                      </button>
                    }
                  </div>
                </form>
              </div>
            </div>
          }

          <!-- ================= PÁGINA 7: MINHA CONTA, PERFIL, PLANO & LGPD ================= -->
          @if (abaAtiva() === 'conta' && usuarioLogado(); as u) {
            <div class="two-col-layout">
              <div class="panel">
                <h2>👤 Dados do Meu Perfil</h2>
                <p class="sub-text">
                  E-mail da conta: <b>{{ u.email }}</b> (verificado ✅)
                </p>

                <form [formGroup]="formPerfil" (ngSubmit)="salvarPerfilUsuario()" class="form-stack">
                  <div class="form-row">
                    <label>
                      Nome Completo
                      <input type="text" formControlName="nome" />
                    </label>
                    <label>
                      Nome de Exibição (Menu Lateral)
                      <input type="text" formControlName="nome_exibicao" placeholder="Como prefere ser chamado" />
                    </label>
                  </div>

                  <div class="form-row">
                    <label>
                      Telefone / WhatsApp
                      <input type="text" formControlName="telefone" placeholder="(11) 99999-9999" />
                    </label>
                    <label>
                      Data de Nascimento
                      <input type="date" formControlName="data_nascimento" />
                    </label>
                  </div>

                  <div class="form-row">
                    <label>
                      Moeda Padrão
                      <input type="text" formControlName="moeda" />
                    </label>
                    <label>
                      Fuso Horário
                      <input type="text" formControlName="fuso" />
                    </label>
                  </div>

                  <button type="submit" class="btn-primary" [disabled]="formPerfil.invalid">
                    💾 Salvar Dados do Perfil
                  </button>
                </form>

                <hr class="divider" />

                <h3>🔐 Alterar Minha Senha</h3>
                <form [formGroup]="formAlterarSenha" (ngSubmit)="submeterAlteracaoSenha()" class="form-stack">
                  <div class="form-row">
                    <label>
                      Senha Atual
                      <input type="password" formControlName="senha_atual" />
                    </label>
                    <label>
                      Nova Senha (mín. 8 caracteres)
                      <input type="password" formControlName="nova_senha" />
                    </label>
                  </div>
                  <button type="submit" class="btn-outline" [disabled]="formAlterarSenha.invalid">
                    Atualizar Senha
                  </button>
                </form>
              </div>

              <div class="panel">
                <h2>💎 Meu Plano & Cartões Vinculados</h2>
                <div class="credit-card-box mb-md">
                  <div class="cc-header">
                    <div>
                      <h3>
                        Plano Atual: {{ u.plano_atual?.nome }} ({{ u.plano_atual?.codigo }})
                      </h3>
                      <small>
                        @if (u.plano_atual?.codigo === 'PRO') {
                          Cartões ilimitados • Importações CSV/PDF ilimitadas • Simulador Price liberado
                        } @else {
                          Até 1 cartão de crédito • Até 5 importações/mês • Sem Simulador Price
                        }
                      </small>
                    </div>
                    <div class="cc-actions-right">
                      @if (u.plano_atual?.codigo === 'FREE') {
                        <button type="button" class="btn-primary" (click)="mudarPlanoUsuario('PRO')">
                          ⚡ Mudar para PRO
                        </button>
                      } @else {
                        <button type="button" class="btn-outline-sm" (click)="mudarPlanoUsuario('FREE')">
                          Testar Plano FREE
                        </button>
                      }
                    </div>
                  </div>
                </div>

                <h3>💳 Cartões da Minha Conta ({{ cartoes().length }})</h3>
                <div class="cards-stack mb-md">
                  @for (c of cartoes(); track c.id) {
                    <div class="fatura-row clickable-row" (click)="irParaAba('cartoes')">
                      <span>💳 <b>{{ c.nome }}</b> (Fecha dia {{ c.dia_fechamento }} • Vence dia {{ c.dia_vencimento }})</span>
                      <strong>Limite: {{ c.limite_total | currency:'BRL' }}</strong>
                    </div>
                  } @empty {
                    <small class="block-muted">Nenhum cartão cadastrado na sua conta.</small>
                  }
                </div>
                <button type="button" class="btn-outline-sm" (click)="irParaAba('cartoes')">
                  ⚙️ Gerenciar Meus Cartões
                </button>

                <hr class="divider" />

                <h3>🛡️ Privacidade & Seus Dados (LGPD)</h3>
                <p class="sub-text">
                  Você pode exportar todos os dados financeiros da sua conta em formato JSON ou encerrar sua conta permanentemente.
                </p>
                <div class="form-buttons">
                  <button type="button" class="btn-outline" (click)="exportarDadosJson()">
                    📥 Exportar Meus Dados (JSON)
                  </button>
                  <button type="button" class="btn-danger-sm" (click)="mostrarConfirmacaoExclusaoConta.set(!mostrarConfirmacaoExclusaoConta())">
                    🗑️ Excluir Minha Conta
                  </button>
                </div>

                @if (mostrarConfirmacaoExclusaoConta()) {
                  <div class="delete-account-box mt-sm">
                    <p>
                      <b>Atenção:</b> Esta ação apagará permanentemente sua conta e todas as suas transações, rendas, cartões e empréstimos.
                    </p>
                    <div class="inline-form">
                      <input
                        type="password"
                        [ngModel]="senhaConfirmacaoExclusao()"
                        (ngModelChange)="senhaConfirmacaoExclusao.set($event)"
                        placeholder="Confirme sua senha..."
                      />
                      <button type="button" class="btn-danger-sm" (click)="confirmarExclusaoConta()">
                        Confirmar Exclusão Definitiva
                      </button>
                    </div>
                  </div>
                }
              </div>
            </div>
          }
        </main>
      </div>
    </div>
    }
  `,
})
export class AppComponent implements OnInit {
  private readonly api = inject(FinanceiroApiService);
  private readonly fb = inject(FormBuilder);

  // Estado de Autenticação & Conta
  readonly usuarioLogado = signal<UsuarioConta | null>(null);
  readonly modoAuth = signal<ModoAuth>('LOGIN');
  readonly authCarregando = signal<boolean>(false);
  readonly authMensagem = signal<string>('');
  readonly authErro = signal<string>('');
  readonly tokenDevGerado = signal<string | null>(null);
  readonly alertaGlobal = signal<string>('');
  readonly mostrarConfirmacaoExclusaoConta = signal<boolean>(false);
  readonly senhaConfirmacaoExclusao = signal<string>('');

  readonly sidebarAberta = signal<boolean>(true);
  readonly abaAtiva = signal<AbaAtiva>('dashboard');
  readonly meioPagamentoSelecionado = signal<MeioPagamento>('DEBITO_PIX');
  readonly expandirFaturaNoGraficoCaixa = signal<boolean>(false);

  readonly hoje = new Date();
  readonly mesSelecionado = signal<number>(this.hoje.getMonth() + 1);
  readonly anoSelecionado = signal<number>(this.hoje.getFullYear());

  // Filtros locais reativos
  readonly buscaTexto = signal<string>('');
  readonly filtroTipo = signal<string>('');
  readonly filtroCategoriaId = signal<number | null>(null);
  readonly filtroCartaoId = signal<number | null>(null);
  readonly filtroModalidadeCredito = signal<'TODAS' | 'ASSINATURAS' | 'AVISTA' | 'PARCELADAS'>('TODAS');

  readonly rendaResumo = signal<RendaResumo | null>(null);
  readonly rendaEmEdicaoId = signal<number | null>(null);

  readonly categorias = signal<Categoria[]>([]);
  readonly cartoes = signal<CartaoCredito[]>([]);
  readonly transacoes = signal<Transacao[]>([]);
  readonly relatorio = signal<RelatorioMensalResponse | null>(null);
  readonly emprestimos = signal<Emprestimo[]>([]);
  readonly emprestimoSelecionadoId = signal<number | null>(null);

  // Estados de Edição (IDs)
  readonly transacaoEmEdicaoId = signal<number | null>(null);
  readonly cartaoEmEdicaoId = signal<number | null>(null);
  readonly emprestimoEmEdicaoId = signal<number | null>(null);

  // Estados de Importação CSV / PDF
  readonly painelCsvAberto = signal<boolean>(false);
  readonly nomeArquivoCsv = signal<string>('');
  readonly conteudoArquivoCsv = signal<string>('');
  readonly conteudoArquivoPdfBase64 = signal<string>('');
  readonly modoImportacaoCsv = signal<'AUTO' | 'CONTA_CORRENTE' | 'FATURA_CARTAO' | 'FATURA_PDF'>('AUTO');
  readonly cartaoIdImportacaoCsv = signal<number | null>(null);
  readonly regraUltimoDiaCredito = signal<boolean>(true);
  readonly ignorarPagamentoFaturaCsv = signal<boolean>(true);
  readonly ignorarDuplicadosCsv = signal<boolean>(true);
  readonly importandoCsv = signal<boolean>(false);
  readonly resultadoImportacaoCsv = signal<ImportacaoExtratoCsvResponse | null>(null);

  readonly emprestimoSelecionado = computed<Emprestimo | null>(() => {
    const id = this.emprestimoSelecionadoId();
    return this.emprestimos().find((e) => e.id === id) ?? null;
  });

  readonly meses = [
    { valor: 1, nome: 'Janeiro' },
    { valor: 2, nome: 'Fevereiro' },
    { valor: 3, nome: 'Março' },
    { valor: 4, nome: 'Abril' },
    { valor: 5, nome: 'Maio' },
    { valor: 6, nome: 'Junho' },
    { valor: 7, nome: 'Julho' },
    { valor: 8, nome: 'Agosto' },
    { valor: 9, nome: 'Setembro' },
    { valor: 10, nome: 'Outubro' },
    { valor: 11, nome: 'Novembro' },
    { valor: 12, nome: 'Dezembro' },
  ];

  readonly nomeMesAtual = computed<string>(() => {
    return this.obterNomeMes(this.mesSelecionado());
  });

  readonly nomeMesAnterior = computed<string>(() => {
    const mAnt = this.mesSelecionado() === 1 ? 12 : this.mesSelecionado() - 1;
    return this.obterNomeMes(mAnt);
  });

  readonly nomeProximoMes = computed<string>(() => {
    const mProx = this.mesSelecionado() === 12 ? 1 : this.mesSelecionado() + 1;
    return this.obterNomeMes(mProx);
  });

  // Listas separadas: Débito/PIX (Caixa) vs Cartão de Crédito
  readonly transacoesCaixaTotal = computed<Transacao[]>(() => {
    return this.transacoes().filter((t) => !t.cartao_credito_id);
  });

  readonly transacoesCreditoTotal = computed<Transacao[]>(() => {
    return this.transacoes().filter((t) => !!t.cartao_credito_id);
  });

  readonly transacoesCaixaFiltradas = computed<Transacao[]>(() => {
    const busca = this.buscaTexto().trim().toLowerCase();
    const tipo = this.filtroTipo();
    const catId = this.filtroCategoriaId();

    return this.transacoesCaixaTotal().filter((t) => {
      if (tipo && t.tipo !== tipo) return false;
      if (catId && t.categoria_id !== catId) return false;
      if (busca && !t.descricao.toLowerCase().includes(busca)) return false;
      return true;
    });
  });

  readonly transacoesCreditoFiltradas = computed<Transacao[]>(() => {
    const busca = this.buscaTexto().trim().toLowerCase();
    const cartaoId = this.filtroCartaoId();
    const mod = this.filtroModalidadeCredito();
    const catId = this.filtroCategoriaId();

    return this.transacoesCreditoTotal().filter((t) => {
      if (cartaoId && t.cartao_credito_id !== cartaoId) return false;
      if (catId && t.categoria_id !== catId) return false;
      if (busca && !t.descricao.toLowerCase().includes(busca)) return false;
      if (mod === 'ASSINATURAS' && t.tipo !== 'DESPESA_FIXA') return false;
      if (
        mod === 'PARCELADAS' &&
        (t.tipo === 'DESPESA_FIXA' || !t.total_parcelas || t.total_parcelas <= 1)
      ) {
        return false;
      }
      if (
        mod === 'AVISTA' &&
        (t.tipo === 'DESPESA_FIXA' || (t.total_parcelas && t.total_parcelas > 1))
      ) {
        return false;
      }
      return true;
    });
  });

  readonly totalCreditoFiltrado = computed<number>(() => {
    return this.transacoesCreditoFiltradas().reduce(
      (acc, item) => acc + Number(item.valor || 0),
      0
    );
  });

  readonly categoriasCaixaAtivas = computed<GastoCategoriaItem[]>(() => {
    const rel = this.relatorio();
    if (!rel) return [];
    return this.expandirFaturaNoGraficoCaixa()
      ? rel.gastos_por_categoria_caixa_expandido
      : rel.gastos_por_categoria;
  });

  readonly fatiasDonutCaixa = computed<FatiaDonut[]>(() => {
    const lista = this.categoriasCaixaAtivas();
    if (!lista.length) return [];
    let acumulado = 0;
    return lista.map((item) => {
      const pct = Number(item.percentual_despesas);
      const dashArray = `${pct} ${100 - pct}`;
      const dashOffset = 25 - acumulado;
      acumulado += pct;
      return { item, dashArray, dashOffset };
    });
  });

  readonly fatiasDonutCredito = computed<FatiaDonut[]>(() => {
    const rel = this.relatorio();
    if (!rel || !rel.gastos_por_categoria_credito.length) return [];
    let acumulado = 0;
    return rel.gastos_por_categoria_credito.map((item) => {
      const pct = Number(item.percentual_despesas);
      const dashArray = `${pct} ${100 - pct}`;
      const dashOffset = 25 - acumulado;
      acumulado += pct;
      return { item, dashArray, dashOffset };
    });
  });

  // Formulários de Autenticação & Conta
  readonly formLogin = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    senha: ['', [Validators.required, Validators.minLength(1)]],
  });

  readonly formRegistro = this.fb.nonNullable.group({
    nome: ['', [Validators.required, Validators.minLength(2)]],
    email: ['', [Validators.required, Validators.email]],
    senha: ['', [Validators.required, Validators.minLength(8)]],
  });

  readonly formVerificarEmail = this.fb.nonNullable.group({
    token: ['', [Validators.required, Validators.minLength(10)]],
  });

  readonly formEsqueciSenha = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
  });

  readonly formResetarSenha = this.fb.nonNullable.group({
    token: ['', [Validators.required, Validators.minLength(10)]],
    nova_senha: ['', [Validators.required, Validators.minLength(8)]],
  });

  readonly formPerfil = this.fb.group({
    nome: ['', [Validators.required, Validators.minLength(2)]],
    nome_exibicao: [''],
    telefone: [''],
    data_nascimento: [''],
    moeda: ['BRL'],
    fuso: ['America/Sao_Paulo'],
  });

  readonly formAlterarSenha = this.fb.nonNullable.group({
    senha_atual: ['', [Validators.required]],
    nova_senha: ['', [Validators.required, Validators.minLength(8)]],
  });

  // Formulário de Fonte de Renda
  readonly formRenda = this.fb.nonNullable.group({
    descricao: ['', [Validators.required, Validators.minLength(2)]],
    valor: [0, [Validators.required, Validators.min(0.01)]],
    tipo: ['FIXA' as TipoRenda, Validators.required],
    dia_recebimento: [5, [Validators.required, Validators.min(1), Validators.max(31)]],
    data_inicio: [`${this.hoje.getFullYear()}-01-01`, Validators.required],
    ativo: [true],
  });

  readonly formTransacao = this.fb.group({
    descricao: ['', [Validators.required, Validators.minLength(2)]],
    valor: [null as number | null, [Validators.required, Validators.min(0.01)]],
    data_competencia: [
      this.hoje.toISOString().substring(0, 10),
      Validators.required,
    ],
    tipo: ['DESPESA_VARIAVEL' as TipoTransacao, Validators.required],
    categoria_id: [1, Validators.required],
    cartao_credito_id: [null as number | null],
    total_parcelas: [1, [Validators.required, Validators.min(1), Validators.max(120)]],
    parcela_inicial: [1, [Validators.required, Validators.min(1), Validators.max(120)]],
  });

  readonly formCategoria = this.fb.nonNullable.group({
    icone: ['🏷️', Validators.required],
    nome: ['', [Validators.required, Validators.minLength(2)]],
  });

  readonly formCartao = this.fb.nonNullable.group({
    nome: ['', [Validators.required, Validators.minLength(2)]],
    limite_total: [10000, [Validators.required, Validators.min(100)]],
    dia_fechamento: [5, [Validators.required, Validators.min(1), Validators.max(31)]],
    dia_vencimento: [12, [Validators.required, Validators.min(1), Validators.max(31)]],
  });

  readonly formEmprestimo = this.fb.group({
    descricao: ['', [Validators.required, Validators.minLength(2)]],
    instituicao: ['Caixa Econômica', [Validators.required]],
    saldo_devedor_inicial: [100000, [Validators.required, Validators.min(1)]],
    taxa_juros_pct: [1.0, [Validators.required, Validators.min(0.01)]],
    prazo_total: [120, [Validators.required, Validators.min(1)]],
    parcelas_pagas: [24, [Validators.required, Validators.min(0)]],
    valor_parcela: [null as number | null],
    saldo_devedor_atual: [null as number | null],
    dia_vencimento: [10, [Validators.required, Validators.min(1), Validators.max(31)]],
    descontado_em_folha: [false],
    data_contratacao: [
      this.hoje.toISOString().substring(0, 10),
      Validators.required,
    ],
  });

  ngOnInit(): void {
    this.recalcularCamposPriceNoFormulario();
    this.verificarParametrosUrlAuth();
    this.restaurarSessaoInicial();
  }

  private extrairMensagemErro(err: unknown, fallback = 'Ocorreu um erro na operação.'): string {
    const httpErr = err as { error?: { detail?: string }; message?: string };
    return httpErr?.error?.detail || httpErr?.message || fallback;
  }

  private verificarParametrosUrlAuth(): void {
    if (typeof window === 'undefined') return;
    const params = new URLSearchParams(window.location.search);
    const acao = params.get('acao');
    const token = params.get('token');
    if (acao === 'verificar-email' && token) {
      this.modoAuth.set('VERIFICAR_EMAIL');
      this.formVerificarEmail.patchValue({ token });
      window.history.replaceState({}, '', window.location.pathname);
      this.submeterVerificacaoEmail();
    } else if (acao === 'resetar-senha' && token) {
      this.modoAuth.set('RESETAR_SENHA');
      this.formResetarSenha.patchValue({ token });
      window.history.replaceState({}, '', window.location.pathname);
    }
  }

  private restaurarSessaoInicial(): void {
    const tokenSalvo =
      typeof localStorage !== 'undefined' ? localStorage.getItem(TOKEN_STORAGE_KEY) : null;
    if (tokenSalvo) {
      this.api.obterMinhaConta().subscribe({
        next: (u) => this.aoAutenticarComSucesso(u),
        error: () => {
          this.tentarRefreshSilencioso();
        },
      });
    } else {
      this.tentarRefreshSilencioso();
    }
  }

  private tentarRefreshSilencioso(): void {
    this.api.refreshSession().subscribe({
      next: (res) => {
        localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
        this.aoAutenticarComSucesso(res.usuario);
      },
      error: () => {
        if (typeof localStorage !== 'undefined') {
          localStorage.removeItem(TOKEN_STORAGE_KEY);
        }
        this.usuarioLogado.set(null);
      },
    });
  }

  private aoAutenticarComSucesso(u: UsuarioConta): void {
    this.usuarioLogado.set(u);
    this.sincronizarFormularioPerfil(u);
    this.authErro.set('');
    this.authMensagem.set('');
    this.carregarDadosBase();
    this.carregarDados();
  }

  private sincronizarFormularioPerfil(u: UsuarioConta): void {
    this.formPerfil.patchValue({
      nome: u.nome,
      nome_exibicao: u.perfil?.nome_exibicao || '',
      telefone: u.perfil?.telefone || '',
      data_nascimento: u.perfil?.data_nascimento || '',
      moeda: u.perfil?.moeda || 'BRL',
      fuso: u.perfil?.fuso || 'America/Sao_Paulo',
    });
  }

  alternarModoAuth(modo: ModoAuth): void {
    this.modoAuth.set(modo);
    this.authErro.set('');
  }

  preencherContaDonoDemo(): void {
    this.formLogin.patchValue({
      email: 'bruno@prumo.app',
      senha: 'Prumo@2026!',
    });
    this.submeterLogin();
  }

  usarTokenDevRapido(): void {
    const tk = this.tokenDevGerado();
    if (!tk) return;
    if (this.modoAuth() === 'ESQUECI_SENHA' || this.modoAuth() === 'RESETAR_SENHA') {
      this.modoAuth.set('RESETAR_SENHA');
      this.formResetarSenha.patchValue({ token: tk });
    } else {
      this.modoAuth.set('VERIFICAR_EMAIL');
      this.formVerificarEmail.patchValue({ token: tk });
      this.submeterVerificacaoEmail();
    }
  }

  submeterLogin(): void {
    if (this.formLogin.invalid) return;
    this.authCarregando.set(true);
    this.authErro.set('');
    const raw = this.formLogin.getRawValue();
    this.api.login(raw).subscribe({
      next: (res) => {
        this.authCarregando.set(false);
        localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
        this.aoAutenticarComSucesso(res.usuario);
      },
      error: (err) => {
        this.authCarregando.set(false);
        const msg = this.extrairMensagemErro(err, 'Falha ao entrar.');
        this.authErro.set(msg);
        if (msg.includes('EMAIL_NAO_VERIFICADO')) {
          this.modoAuth.set('VERIFICAR_EMAIL');
        }
      },
    });
  }

  submeterRegistro(): void {
    if (this.formRegistro.invalid) return;
    this.authCarregando.set(true);
    this.authErro.set('');
    const raw = this.formRegistro.getRawValue();
    this.api.registrarUsuario(raw).subscribe({
      next: (res) => {
        this.authCarregando.set(false);
        this.authMensagem.set(res.mensagem);
        this.tokenDevGerado.set(res.token_dev || null);
        this.modoAuth.set('VERIFICAR_EMAIL');
        if (res.token_dev) {
          this.formVerificarEmail.patchValue({ token: res.token_dev });
        }
      },
      error: (err) => {
        this.authCarregando.set(false);
        this.authErro.set(this.extrairMensagemErro(err, 'Não foi possível criar a conta.'));
      },
    });
  }

  submeterVerificacaoEmail(): void {
    if (this.formVerificarEmail.invalid) return;
    this.authCarregando.set(true);
    this.authErro.set('');
    const token = this.formVerificarEmail.controls.token.value.trim();
    this.api.verificarEmail(token).subscribe({
      next: (res) => {
        this.authCarregando.set(false);
        this.tokenDevGerado.set(null);
        localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
        this.aoAutenticarComSucesso(res.usuario);
      },
      error: (err) => {
        this.authCarregando.set(false);
        this.authErro.set(this.extrairMensagemErro(err, 'Código inválido ou expirado.'));
      },
    });
  }

  submeterEsqueciSenha(): void {
    if (this.formEsqueciSenha.invalid) return;
    this.authCarregando.set(true);
    this.authErro.set('');
    const email = this.formEsqueciSenha.controls.email.value;
    this.api.esqueciSenha(email).subscribe({
      next: (res) => {
        this.authCarregando.set(false);
        this.authMensagem.set(res.mensagem);
        this.tokenDevGerado.set(res.token_dev || null);
        this.modoAuth.set('RESETAR_SENHA');
        if (res.token_dev) {
          this.formResetarSenha.patchValue({ token: res.token_dev });
        }
      },
      error: (err) => {
        this.authCarregando.set(false);
        this.authErro.set(this.extrairMensagemErro(err));
      },
    });
  }

  submeterResetarSenha(): void {
    if (this.formResetarSenha.invalid) return;
    this.authCarregando.set(true);
    this.authErro.set('');
    const raw = this.formResetarSenha.getRawValue();
    this.api.resetarSenha(raw).subscribe({
      next: (res) => {
        this.authCarregando.set(false);
        this.tokenDevGerado.set(null);
        this.authMensagem.set(res.mensagem);
        this.modoAuth.set('LOGIN');
      },
      error: (err) => {
        this.authCarregando.set(false);
        this.authErro.set(this.extrairMensagemErro(err));
      },
    });
  }

  sairDaConta(): void {
    this.api.logout().subscribe({
      complete: () => {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
        this.usuarioLogado.set(null);
        this.relatorio.set(null);
        this.transacoes.set([]);
        this.cartoes.set([]);
        this.emprestimos.set([]);
        this.rendaResumo.set(null);
      },
    });
  }

  salvarPerfilUsuario(): void {
    if (this.formPerfil.invalid) return;
    const raw = this.formPerfil.getRawValue();
    this.api
      .atualizarMeuPerfil({
        nome: raw.nome || undefined,
        nome_exibicao: raw.nome_exibicao || null,
        telefone: raw.telefone || null,
        data_nascimento: raw.data_nascimento || null,
        moeda: raw.moeda || 'BRL',
        fuso: raw.fuso || 'America/Sao_Paulo',
      })
      .subscribe({
        next: (u) => {
          this.usuarioLogado.set(u);
          this.alertaGlobal.set('✅ Perfil atualizado com sucesso!');
        },
        error: (err) => this.alertaGlobal.set(this.extrairMensagemErro(err)),
      });
  }

  submeterAlteracaoSenha(): void {
    if (this.formAlterarSenha.invalid) return;
    const raw = this.formAlterarSenha.getRawValue();
    this.api.alterarMinhaSenha(raw).subscribe({
      next: (res) => {
        this.formAlterarSenha.reset();
        this.alertaGlobal.set(`✅ ${res.mensagem}`);
      },
      error: (err) => this.alertaGlobal.set(this.extrairMensagemErro(err)),
    });
  }

  mudarPlanoUsuario(codigo: 'FREE' | 'PRO'): void {
    this.api.trocarPlano(codigo).subscribe({
      next: (u) => {
        this.usuarioLogado.set(u);
        this.alertaGlobal.set(`💎 Plano alterado para ${u.plano_atual?.nome} (${codigo})!`);
      },
      error: (err) => this.alertaGlobal.set(this.extrairMensagemErro(err)),
    });
  }

  exportarDadosJson(): void {
    this.api.exportarMeusDados().subscribe((dados) => {
      const blob = new Blob([JSON.stringify(dados, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `prumo-meus-dados-${new Date().toISOString().substring(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    });
  }

  confirmarExclusaoConta(): void {
    const senha = this.senhaConfirmacaoExclusao().trim();
    if (!senha) return;
    this.api.excluirMinhaConta(senha).subscribe({
      next: () => {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
        this.mostrarConfirmacaoExclusaoConta.set(false);
        this.senhaConfirmacaoExclusao.set('');
        this.usuarioLogado.set(null);
        this.authMensagem.set('Sua conta e todos os seus dados foram excluídos permanentemente.');
      },
      error: (err) => this.alertaGlobal.set(this.extrairMensagemErro(err)),
    });
  }

  obterNomeMes(valorMes: number): string {
    return this.meses.find((m) => m.valor === Number(valorMes))?.nome ?? `Mês ${valorMes}`;
  }

  irParaAba(aba: AbaAtiva): void {
    this.abaAtiva.set(aba);
    if (!this.transacaoEmEdicaoId()) {
      if (aba === 'credito') {
        this.selecionarMeioPagamento('CARTAO_CREDITO');
        if (this.formTransacao.controls.tipo.value === 'RECEITA') {
          this.formTransacao.patchValue({ tipo: 'DESPESA_VARIAVEL' });
        }
      } else if (aba === 'gasto_mensal') {
        this.selecionarMeioPagamento('DEBITO_PIX');
      }
    }
  }

  irParaFaturaDeMes(mes: number, ano: number): void {
    this.mesSelecionado.set(Number(mes));
    this.anoSelecionado.set(Number(ano));
    this.irParaAba('credito');
    this.sincronizarDataPadraoFormulario();
    this.carregarDados();
  }

  irParaGastoMensalDeMes(mes: number, ano: number): void {
    this.mesSelecionado.set(Number(mes));
    this.anoSelecionado.set(Number(ano));
    this.irParaAba('gasto_mensal');
    this.sincronizarDataPadraoFormulario();
    this.carregarDados();
  }

  private sincronizarDataPadraoFormulario(): void {
    if (this.transacaoEmEdicaoId()) return;
    const m = String(this.mesSelecionado()).padStart(2, '0');
    const a = this.anoSelecionado();
    this.formTransacao.patchValue({
      data_competencia: `${a}-${m}-05`,
    });
  }

  selecionarMeioPagamento(meio: MeioPagamento): void {
    this.meioPagamentoSelecionado.set(meio);
    if (meio === 'DEBITO_PIX') {
      this.formTransacao.patchValue({ cartao_credito_id: null });
    } else {
      const listaCartoes = this.cartoes();
      if (listaCartoes.length > 0 && !this.formTransacao.controls.cartao_credito_id.value) {
        this.formTransacao.patchValue({ cartao_credito_id: listaCartoes[0].id });
      }
    }
  }

  aoMudarTipoLancamento(): void {
    const tipo = this.formTransacao.controls.tipo.value;
    if (tipo === 'RECEITA') {
      this.meioPagamentoSelecionado.set('DEBITO_PIX');
      this.formTransacao.patchValue({
        cartao_credito_id: null,
        total_parcelas: 1,
        parcela_inicial: 1,
      });
    } else if (tipo === 'DESPESA_FIXA') {
      this.formTransacao.patchValue({
        total_parcelas: 1,
        parcela_inicial: 1,
      });
    }
  }

  obterNomeCartao(cartaoId: number | null): string {
    if (!cartaoId) return 'Cartão';
    return this.cartoes().find((c) => c.id === cartaoId)?.nome ?? `Cartão #${cartaoId}`;
  }

  navegarMes(delta: number): void {
    let m = this.mesSelecionado() + delta;
    let a = this.anoSelecionado();
    if (m < 1) {
      m = 12;
      a -= 1;
    } else if (m > 12) {
      m = 1;
      a += 1;
    }
    this.mesSelecionado.set(m);
    this.anoSelecionado.set(a);
    this.sincronizarDataPadraoFormulario();
    this.carregarDados();
  }

  previaParcelaAtual(): number {
    const pagas = Number(this.formEmprestimo.controls.parcelas_pagas.value || 0);
    const total = Number(this.formEmprestimo.controls.prazo_total.value || 1);
    return Math.min(pagas + 1, total);
  }

  previaParcelasRestantes(): number {
    const pagas = Number(this.formEmprestimo.controls.parcelas_pagas.value || 0);
    const total = Number(this.formEmprestimo.controls.prazo_total.value || 1);
    return Math.max(total - pagas, 0);
  }

  atualizarPreviaEmprestimo(): void {
    if (!this.emprestimoEmEdicaoId()) {
      this.recalcularCamposPriceNoFormulario();
    }
  }

  recalcularCamposPriceNoFormulario(): void {
    const pv = Number(this.formEmprestimo.controls.saldo_devedor_inicial.value || 0);
    const taxaPct = Number(this.formEmprestimo.controls.taxa_juros_pct.value || 0);
    const n = Number(this.formEmprestimo.controls.prazo_total.value || 0);
    const pagas = Number(this.formEmprestimo.controls.parcelas_pagas.value || 0);

    if (pv <= 0 || taxaPct <= 0 || n <= 0 || pagas >= n) return;
    const i = taxaPct / 100.0;
    const fator = Math.pow(1 + i, n);
    const pmt = Number((pv * ((i * fator) / (fator - 1))).toFixed(2));

    let saldo = pv;
    for (let k = 0; k < pagas; k++) {
      const juros = Number((saldo * i).toFixed(2));
      const amort = pmt - juros;
      saldo = Math.max(0, Number((saldo - amort).toFixed(2)));
    }

    this.formEmprestimo.patchValue(
      {
        valor_parcela: pmt,
        saldo_devedor_atual: saldo,
      },
      { emitEvent: false }
    );
  }

  carregarDadosBase(): void {
    if (!this.usuarioLogado()) return;
    this.api.listarCategorias().subscribe((cats) => {
      this.categorias.set(cats);
      if (cats.length > 0) {
        this.formTransacao.patchValue({ categoria_id: cats[0].id });
      }
    });
    this.api.obterResumoRendas().subscribe((rr) => this.rendaResumo.set(rr));
    this.api.listarCartoes().subscribe((cs) => {
      this.cartoes.set(cs);
      if (cs.length > 0 && !this.cartaoIdImportacaoCsv()) {
        this.cartaoIdImportacaoCsv.set(cs[0].id);
      }
    });
    this.api.listarEmprestimos().subscribe((emps) => {
      this.emprestimos.set(emps);
      if (emps.length > 0 && !this.emprestimoSelecionadoId()) {
        this.emprestimoSelecionadoId.set(emps[0].id);
      }
    });
  }

  carregarDados(): void {
    if (!this.usuarioLogado()) return;
    const mes = this.mesSelecionado();
    const ano = this.anoSelecionado();

    this.api.obterResumoRendas().subscribe((rr) => this.rendaResumo.set(rr));

    this.api.obterRelatorioMensal(mes, ano).subscribe((rel) => {
      this.relatorio.set(rel);
    });

    this.api
      .listarTransacoes({
        mes,
        ano,
      })
      .subscribe((lista) => this.transacoes.set(lista));

    this.api.listarCartoes().subscribe((cs) => {
      this.cartoes.set(cs);
      if (cs.length > 0 && !this.cartaoIdImportacaoCsv()) {
        this.cartaoIdImportacaoCsv.set(cs[0].id);
      }
    });
  }

  alterarMes(novoMes: number): void {
    this.mesSelecionado.set(Number(novoMes));
    this.sincronizarDataPadraoFormulario();
    this.carregarDados();
  }

  alterarAno(novoAno: number): void {
    this.anoSelecionado.set(Number(novoAno));
    this.sincronizarDataPadraoFormulario();
    this.carregarDados();
  }

  // --- Transações (Criar e Editar) ---
  iniciarEdicaoTransacao(t: Transacao): void {
    this.transacaoEmEdicaoId.set(t.id);
    this.meioPagamentoSelecionado.set(
      t.cartao_credito_id ? 'CARTAO_CREDITO' : 'DEBITO_PIX'
    );
    this.formTransacao.patchValue({
      descricao: t.descricao,
      valor: Number(t.valor),
      data_competencia: t.data_competencia,
      tipo: t.tipo,
      categoria_id: t.categoria_id,
      cartao_credito_id: t.cartao_credito_id,
      total_parcelas: t.total_parcelas || 1,
      parcela_inicial: t.parcela_atual || 1,
    });
  }

  cancelarEdicaoTransacao(): void {
    this.transacaoEmEdicaoId.set(null);
    const padraoMeio: MeioPagamento =
      this.abaAtiva() === 'credito' ? 'CARTAO_CREDITO' : 'DEBITO_PIX';
    this.selecionarMeioPagamento(padraoMeio);
    this.formTransacao.patchValue({
      descricao: '',
      valor: null,
      total_parcelas: 1,
      parcela_inicial: 1,
    });
  }

  salvarTransacao(): void {
    if (this.formTransacao.invalid) return;
    const raw = this.formTransacao.getRawValue();
    const ehReceita = raw.tipo === 'RECEITA';
    const usaCartao = !ehReceita && this.meioPagamentoSelecionado() === 'CARTAO_CREDITO';
    const cartaoIdFinal = usaCartao && raw.cartao_credito_id ? Number(raw.cartao_credito_id) : null;
    const editId = this.transacaoEmEdicaoId();

    if (editId) {
      this.api
        .atualizarTransacao(editId, {
          descricao: raw.descricao!,
          valor: Number(raw.valor),
          data_competencia: raw.data_competencia!,
          tipo: raw.tipo!,
          categoria_id: Number(raw.categoria_id),
          cartao_credito_id: cartaoIdFinal,
        })
        .subscribe(() => {
          this.cancelarEdicaoTransacao();
          this.carregarDados();
        });
      return;
    }

    this.api
      .criarTransacao({
        descricao: raw.descricao!,
        valor: Number(raw.valor),
        data_competencia: raw.data_competencia!,
        tipo: raw.tipo!,
        categoria_id: Number(raw.categoria_id),
        cartao_credito_id: cartaoIdFinal,
        efetivada: true,
        total_parcelas:
          ehReceita || raw.tipo === 'DESPESA_FIXA' ? 1 : Number(raw.total_parcelas || 1),
        parcela_inicial:
          ehReceita || raw.tipo === 'DESPESA_FIXA' ? 1 : Number(raw.parcela_inicial || 1),
      })
      .subscribe(() => {
        this.cancelarEdicaoTransacao();
        this.carregarDados();
      });
  }

  excluirTransacao(id: number, excluirTodasParcelas = false): void {
    this.api.deletarTransacao(id, excluirTodasParcelas).subscribe(() => this.carregarDados());
  }

  // --- Importação Automática de Extrato CSV ou Fatura PDF ---
  aoSelecionarArquivoCsv(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (!input.files || input.files.length === 0) return;
    const file = input.files[0];
    this.nomeArquivoCsv.set(file.name);

    const ehPdf =
      file.name.toLowerCase().endsWith('.pdf') || file.type === 'application/pdf';

    if (ehPdf) {
      this.conteudoArquivoCsv.set('');
      this.modoImportacaoCsv.set('FATURA_PDF');
      const reader = new FileReader();
      reader.onload = () => {
        const dataUrl = String(reader.result || '');
        const b64 = dataUrl.includes(',') ? dataUrl.split(',')[1] : dataUrl;
        this.conteudoArquivoPdfBase64.set(b64);
      };
      reader.readAsDataURL(file);
    } else {
      this.conteudoArquivoPdfBase64.set('');
      if (this.modoImportacaoCsv() === 'FATURA_PDF') {
        this.modoImportacaoCsv.set('AUTO');
      }
      const reader = new FileReader();
      reader.onload = () => {
        const texto = String(reader.result || '');
        this.conteudoArquivoCsv.set(texto);
      };
      reader.readAsText(file, 'utf-8');
    }
  }

  processarImportacaoCsv(): void {
    const conteudoCsv = this.conteudoArquivoCsv();
    const conteudoPdf = this.conteudoArquivoPdfBase64();
    if ((!conteudoCsv && !conteudoPdf) || this.importandoCsv()) return;

    this.importandoCsv.set(true);
    this.api
      .importarExtratoCsv({
        conteudo_csv: conteudoCsv || undefined,
        conteudo_pdf_base64: conteudoPdf || undefined,
        nome_arquivo: this.nomeArquivoCsv() || undefined,
        modo_importacao: this.modoImportacaoCsv(),
        cartao_credito_id: this.cartaoIdImportacaoCsv(),
        regra_ultimo_dia_credito_proximo_mes: this.regraUltimoDiaCredito(),
        ignorar_fatura_cartao_no_extrato: this.ignorarPagamentoFaturaCsv(),
        ignorar_duplicados: this.ignorarDuplicadosCsv(),
      })
      .subscribe({
        next: (res) => {
          this.importandoCsv.set(false);
          this.resultadoImportacaoCsv.set(res);
          if (res.meses_afetados.length > 0) {
            const primeiroMesAno = res.meses_afetados[0].split('/');
            if (primeiroMesAno.length === 2) {
              this.mesSelecionado.set(Number(primeiroMesAno[0]));
              this.anoSelecionado.set(Number(primeiroMesAno[1]));
            }
          }
          this.carregarDados();
        },
        error: (err) => {
          this.importandoCsv.set(false);
          this.alertaGlobal.set(this.extrairMensagemErro(err, 'Limite ou erro na importação.'));
        },
      });
  }

  // --- Fontes de Renda (Criar, Editar e Excluir) ---
  iniciarEdicaoRenda(r: Renda): void {
    this.rendaEmEdicaoId.set(r.id);
    this.formRenda.patchValue({
      descricao: r.descricao,
      valor: Number(r.valor),
      tipo: r.tipo,
      dia_recebimento: r.dia_recebimento,
      data_inicio: r.data_inicio,
      ativo: r.ativo,
    });
  }

  cancelarEdicaoRenda(): void {
    this.rendaEmEdicaoId.set(null);
    this.formRenda.reset({
      descricao: '',
      valor: 0,
      tipo: 'FIXA',
      dia_recebimento: 5,
      data_inicio: `${this.hoje.getFullYear()}-01-01`,
      ativo: true,
    });
  }

  salvarRenda(): void {
    if (this.formRenda.invalid) return;
    const raw = this.formRenda.getRawValue();
    const editId = this.rendaEmEdicaoId();

    if (editId) {
      this.api
        .atualizarRenda(editId, {
          descricao: raw.descricao,
          valor: Number(raw.valor),
          tipo: raw.tipo,
          dia_recebimento: Number(raw.dia_recebimento),
          data_inicio: raw.data_inicio,
          ativo: Boolean(raw.ativo),
        })
        .subscribe(() => {
          this.cancelarEdicaoRenda();
          this.carregarDados();
        });
      return;
    }

    this.api
      .criarRenda({
        descricao: raw.descricao,
        valor: Number(raw.valor),
        tipo: raw.tipo,
        dia_recebimento: Number(raw.dia_recebimento),
        data_inicio: raw.data_inicio,
        ativo: Boolean(raw.ativo),
      })
      .subscribe(() => {
        this.cancelarEdicaoRenda();
        this.carregarDados();
      });
  }

  excluirRenda(id: number): void {
    this.api.deletarRenda(id).subscribe(() => this.carregarDados());
  }

  salvarCategoria(): void {
    if (this.formCategoria.invalid) return;
    const raw = this.formCategoria.getRawValue();
    this.api.criarCategoria(raw).subscribe((nova) => {
      this.categorias.update((atuais) => [...atuais, nova]);
      this.formTransacao.patchValue({ categoria_id: nova.id });
      this.formCategoria.reset({ icone: '🏷️', nome: '' });
    });
  }

  // --- Cartões de Crédito (Criar, Editar e Excluir) ---
  iniciarEdicaoCartao(cartao: CartaoCredito): void {
    this.cartaoEmEdicaoId.set(cartao.id);
    this.formCartao.patchValue({
      nome: cartao.nome,
      limite_total: Number(cartao.limite_total),
      dia_fechamento: cartao.dia_fechamento,
      dia_vencimento: cartao.dia_vencimento,
    });
  }

  cancelarEdicaoCartao(): void {
    this.cartaoEmEdicaoId.set(null);
    this.formCartao.reset({
      nome: '',
      limite_total: 10000,
      dia_fechamento: 5,
      dia_vencimento: 12,
    });
  }

  salvarCartao(): void {
    if (this.formCartao.invalid) return;
    const raw = this.formCartao.getRawValue();
    const editId = this.cartaoEmEdicaoId();

    if (editId) {
      this.api.atualizarCartao(editId, raw).subscribe({
        next: () => {
          this.cancelarEdicaoCartao();
          this.carregarDados();
        },
        error: (err) => this.alertaGlobal.set(this.extrairMensagemErro(err)),
      });
      return;
    }

    this.api.criarCartao(raw).subscribe({
      next: (novo) => {
        this.cancelarEdicaoCartao();
        this.cartoes.update((atuais) => [...atuais, novo]);
        this.formTransacao.patchValue({ cartao_credito_id: novo.id });
        this.carregarDados();
      },
      error: (err) => this.alertaGlobal.set(this.extrairMensagemErro(err)),
    });
  }

  excluirCartao(cartao: CartaoCredito): void {
    this.api.deletarCartao(cartao.id).subscribe(() => {
      if (this.formTransacao.controls.cartao_credito_id.value === cartao.id) {
        this.formTransacao.patchValue({ cartao_credito_id: null });
        this.meioPagamentoSelecionado.set('DEBITO_PIX');
      }
      this.carregarDados();
    });
  }

  // --- Empréstimos (Criar, Editar e Excluir) ---
  aoDigitarDescricaoEmprestimo(): void {
    const desc = (this.formEmprestimo.controls.descricao.value || '').toLowerCase();
    if (desc.includes('consignado')) {
      this.formEmprestimo.patchValue({ descontado_em_folha: true }, { emitEvent: false });
    }
  }

  iniciarEdicaoEmprestimo(emp: Emprestimo, event: Event): void {
    event.stopPropagation();
    this.emprestimoEmEdicaoId.set(emp.id);
    this.formEmprestimo.patchValue({
      descricao: emp.descricao,
      instituicao: emp.instituicao,
      saldo_devedor_inicial: Number(emp.saldo_devedor_inicial),
      taxa_juros_pct: Number((Number(emp.taxa_juros_mensal) * 100).toFixed(4)),
      prazo_total: emp.prazo_total,
      parcelas_pagas: emp.parcelas_pagas,
      valor_parcela: Number(emp.valor_parcela),
      saldo_devedor_atual: Number(emp.saldo_devedor_atual),
      dia_vencimento: emp.dia_vencimento,
      descontado_em_folha: Boolean(emp.descontado_em_folha),
      data_contratacao: emp.data_contratacao,
    });
  }

  cancelarEdicaoEmprestimo(): void {
    this.emprestimoEmEdicaoId.set(null);
    this.formEmprestimo.patchValue({ descricao: '', descontado_em_folha: false });
    this.recalcularCamposPriceNoFormulario();
  }

  salvarEmprestimo(): void {
    if (this.formEmprestimo.invalid) return;
    const raw = this.formEmprestimo.getRawValue();
    const taxaDecimal = Number((Number(raw.taxa_juros_pct) / 100.0).toFixed(6));
    const descontadoEmFolha =
      Boolean(raw.descontado_em_folha) ||
      (raw.descricao || '').toLowerCase().includes('consignado');
    const editId = this.emprestimoEmEdicaoId();

    if (editId) {
      this.api
        .atualizarEmprestimo(editId, {
          descricao: raw.descricao!,
          instituicao: raw.instituicao || 'Banco / Financiadora',
          saldo_devedor_inicial: Number(raw.saldo_devedor_inicial),
          saldo_devedor_atual: Number(raw.saldo_devedor_atual),
          taxa_juros_mensal: taxaDecimal,
          prazo_total: Number(raw.prazo_total),
          parcelas_pagas: Number(raw.parcelas_pagas || 0),
          valor_parcela: Number(raw.valor_parcela),
          dia_vencimento: Number(raw.dia_vencimento || 10),
          descontado_em_folha: descontadoEmFolha,
        })
        .subscribe((atualizado) => {
          this.emprestimos.update((lista) =>
            lista.map((item) => (item.id === atualizado.id ? atualizado : item))
          );
          this.cancelarEdicaoEmprestimo();
          this.carregarDados();
        });
      return;
    }

    this.api
      .criarEmprestimo({
        descricao: raw.descricao!,
        instituicao: raw.instituicao || 'Banco / Financiadora',
        saldo_devedor_inicial: Number(raw.saldo_devedor_inicial),
        saldo_devedor_atual: raw.saldo_devedor_atual ? Number(raw.saldo_devedor_atual) : null,
        taxa_juros_mensal: taxaDecimal,
        prazo_total: Number(raw.prazo_total),
        parcelas_pagas: Number(raw.parcelas_pagas || 0),
        valor_parcela: raw.valor_parcela ? Number(raw.valor_parcela) : null,
        dia_vencimento: Number(raw.dia_vencimento || 10),
        descontado_em_folha: descontadoEmFolha,
        data_contratacao: raw.data_contratacao!,
      })
      .subscribe((novo) => {
        this.emprestimos.update((lista) => [...lista, novo]);
        this.emprestimoSelecionadoId.set(novo.id);
        this.formEmprestimo.patchValue({ descricao: '', descontado_em_folha: false });
        this.carregarDados();
      });
  }

  pagarParcelaAtual(emp: Emprestimo, event: Event): void {
    event.stopPropagation();
    this.api.pagarParcelaEmprestimo(emp.id).subscribe((atualizado) => {
      this.emprestimos.update((lista) =>
        lista.map((item) => (item.id === atualizado.id ? atualizado : item))
      );
      this.carregarDados();
    });
  }

  excluirEmprestimo(emp: Emprestimo, event: Event): void {
    event.stopPropagation();
    this.api.deletarEmprestimo(emp.id).subscribe(() => {
      const restantes = this.emprestimos().filter((e) => e.id !== emp.id);
      this.emprestimos.set(restantes);
      if (this.emprestimoSelecionadoId() === emp.id) {
        this.emprestimoSelecionadoId.set(restantes.length > 0 ? restantes[0].id : null);
      }
      this.carregarDados();
    });
  }

  minPct(valor: number): number {
    return Math.min(Math.max(Number(valor) || 0, 0), 100);
  }
}
