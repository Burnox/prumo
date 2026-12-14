import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { obterApiBaseUrl } from '../config/api.config';

export type TipoTransacao = 'RECEITA' | 'DESPESA_FIXA' | 'DESPESA_VARIAVEL';
export type TipoRenda = 'FIXA' | 'VARIAVEL';

export interface Renda {
  id: number;
  descricao: string;
  valor: number;
  tipo: TipoRenda;
  dia_recebimento: number;
  data_inicio: string;
  data_fim: string | null;
  ativo: boolean;
  criado_em?: string;
}

export interface RendaResumo {
  rendas: Renda[];
  total_renda_fixa_mensal: number;
  total_renda_variavel_estimada: number;
  total_geral: number;
  quantidade_fixas_ativas: number;
  quantidade_variaveis_ativas: number;
}

export interface PerfilUsuario {
  nome_exibicao: string | null;
  telefone: string | null;
  data_nascimento: string | null;
  moeda: string;
  fuso: string;
  onboarding_concluido: boolean;
}

export interface PlanoUsuario {
  id: number;
  codigo: 'FREE' | 'PRO' | string;
  nome: string;
  preco_mensal: number;
  limites: {
    max_cartoes: number | null;
    max_importacoes_mes: number | null;
    simulador_amortizacao: boolean;
  };
}

export interface UsuarioConta {
  id: string;
  email: string;
  nome: string;
  ativo: boolean;
  email_verificado: boolean;
  criado_em: string;
  perfil: PerfilUsuario | null;
  plano_atual: PlanoUsuario | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  usuario: UsuarioConta;
}

export interface MensagemResponse {
  mensagem: string;
  token_dev?: string | null;
}

export interface Categoria {
  id: number;
  nome: string;
  icone: string | null;
  sistema?: boolean;
}

export interface LancamentoRecorrente {
  id: number;
  descricao: string;
  valor: number;
  dia_vencimento: number;
  tipo: TipoTransacao;
  categoria_id: number;
  cartao_credito_id: number | null;
  ativo: boolean;
  data_inicio: string;
  categoria?: Categoria;
}

export interface FaturaCartao {
  id: number;
  cartao_id: number;
  mes_referencia: number;
  ano_referencia: number;
  data_vencimento: string;
  valor_acumulado: number;
  status: 'ABERTA' | 'FECHADA' | 'PAGA';
}

export interface CartaoCredito {
  id: number;
  nome: string;
  limite_total: number;
  dia_fechamento: number;
  dia_vencimento: number;
  faturas: FaturaCartao[];
}

export interface Transacao {
  id: number;
  descricao: string;
  valor: number;
  data_competencia: string;
  tipo: TipoTransacao;
  efetivada: boolean;
  categoria_id: number;
  cartao_credito_id: number | null;
  fatura_id: number | null;
  impacta_saldo_diario: boolean;
  parcela_atual: number | null;
  total_parcelas: number | null;
  grupo_parcelamento: string | null;
  origem_recorrente_id: number | null;
  origem_emprestimo_id: number | null;
  origem_renda_id?: number | null;
  categoria?: Categoria;
}

export interface GastoCategoriaItem {
  categoria_id: number;
  categoria_nome: string;
  icone: string;
  total: number;
  percentual_despesas: number;
  percentual_receitas: number;
  quantidade_lancamentos: number;
  cor: string;
}

export interface SugestaoCorteItem {
  titulo: string;
  descricao: string;
  categoria_alvo: string;
  severidade: 'ALTA' | 'MEDIA' | 'BAIXA' | 'POSITIVA';
  gasto_atual: number;
  meta_sugerida: number;
  economia_mensal_estimada: number;
  economia_anual_estimada: number;
}

export interface Regra503020Resumo {
  gastos_fixos_valor: number;
  gastos_fixos_pct: number;
  gastos_fixos_meta_pct: number;
  gastos_variaveis_valor: number;
  gastos_variaveis_pct: number;
  gastos_variaveis_meta_pct: number;
  reserva_poupanca_valor: number;
  reserva_poupanca_pct: number;
  reserva_poupanca_meta_pct: number;
}

export interface FaturaMesAnteriorItem {
  cartao_id: number;
  cartao_nome: string;
  mes_referencia: number;
  ano_referencia: number;
  dia_fechamento: number;
  dia_vencimento: number;
  data_vencimento_no_mes: string;
  valor_fatura: number;
  quantidade_lancamentos: number;
}

export interface RelatorioMensalResponse {
  mes: number;
  ano: number;
  mes_anterior: number;
  ano_anterior: number;
  proximo_mes: number;
  proximo_ano: number;
  total_receitas: number;
  despesas_fixas: number;
  despesas_variaveis_vista: number;
  despesas_debito_pix_total: number;
  fatura_cartao_mes_anterior: number;
  faturas_mes_anterior_detalhe: FaturaMesAnteriorItem[];
  total_gasto_mensal_caixa: number;
  saldo_mensal_caixa: number;
  taxa_poupanca_caixa_pct: number;
  despesas_cartao_credito: number;
  despesas_cartao_fixas: number;
  despesas_cartao_variaveis_vista: number;
  despesas_cartao_parceladas: number;
  quantidade_compras_credito: number;
  comprometimento_renda_cartao_pct: number;
  limite_total_cartoes: number;
  total_despesas: number;
  saldo_bancario_disponivel: number;
  resultado_liquido_mensal: number;
  taxa_poupanca_pct: number;
  regra_50_30_20: Regra503020Resumo;
  gastos_por_categoria: GastoCategoriaItem[];
  gastos_por_categoria_caixa_expandido: GastoCategoriaItem[];
  gastos_por_categoria_credito: GastoCategoriaItem[];
  sugestoes_corte: SugestaoCorteItem[];
  potencial_economia_mensal: number;
  potencial_economia_anual: number;
}

export interface Emprestimo {
  id: number;
  descricao: string;
  instituicao: string;
  valor_liberado: number | null;
  saldo_devedor_inicial: number;
  saldo_devedor_atual: number;
  iof_encargos_financiados: number;
  percentual_iof_encargos: number;
  taxa_juros_mensal: number;
  taxa_juros_anual: number | null;
  cet_mensal: number | null;
  cet_anual: number | null;
  prazo_total: number;
  parcelas_pagas: number;
  parcelas_restantes: number;
  parcela_atual_numero: number;
  percentual_concluido: number;
  valor_parcela: number;
  total_contratado_nominal: number;
  total_ja_pago: number;
  total_nominal_restante: number;
  juros_futuros_restantes: number;
  dia_vencimento: number;
  descontado_em_folha: boolean;
  data_contratacao: string;
  data_proxima_parcela: string | null;
}

export interface ItemImportadoResumo {
  linha: number;
  data_original: string;
  data_competencia_lancada: string;
  historico: string;
  descricao: string;
  valor: number;
  tipo: TipoTransacao;
  categoria_nome: string;
  meio_pagamento: string;
  deslocado_proximo_mes: boolean;
  status: 'IMPORTADO' | 'IGNORADO_DUPLICADO' | 'IGNORADO_PAGAMENTO_FATURA';
  motivo: string | null;
}

export interface ImportacaoExtratoCsvResponse {
  total_linhas_lidas: number;
  total_importados: number;
  total_ignorados: number;
  total_deslocados_proximo_mes: number;
  meses_afetados: string[];
  itens: ItemImportadoResumo[];
}

@Injectable({ providedIn: 'root' })
export class FinanceiroApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = obterApiBaseUrl();

  // --- Autenticação & Segurança ---
  registrarUsuario(payload: {
    nome: string;
    email: string;
    senha: string;
  }): Observable<MensagemResponse> {
    return this.http.post<MensagemResponse>(`${this.baseUrl}/auth/registro`, payload);
  }

  login(payload: { email: string; senha: string }): Observable<TokenResponse> {
    return this.http.post<TokenResponse>(`${this.baseUrl}/auth/login`, payload);
  }

  verificarEmail(token: string): Observable<TokenResponse> {
    return this.http.post<TokenResponse>(`${this.baseUrl}/auth/verificar-email`, { token });
  }

  reenviarVerificacao(email: string): Observable<MensagemResponse> {
    return this.http.post<MensagemResponse>(`${this.baseUrl}/auth/reenviar-verificacao`, {
      email,
    });
  }

  esqueciSenha(email: string): Observable<MensagemResponse> {
    return this.http.post<MensagemResponse>(`${this.baseUrl}/auth/esqueci-senha`, { email });
  }

  resetarSenha(payload: { token: string; nova_senha: string }): Observable<MensagemResponse> {
    return this.http.post<MensagemResponse>(`${this.baseUrl}/auth/resetar-senha`, payload);
  }

  refreshSession(): Observable<TokenResponse> {
    return this.http.post<TokenResponse>(`${this.baseUrl}/auth/refresh`, {});
  }

  logout(): Observable<MensagemResponse> {
    return this.http.post<MensagemResponse>(`${this.baseUrl}/auth/logout`, {});
  }

  // --- Minha Conta, Perfil & Planos ---
  obterMinhaConta(): Observable<UsuarioConta> {
    return this.http.get<UsuarioConta>(`${this.baseUrl}/usuarios/me`);
  }

  atualizarMeuPerfil(payload: {
    nome?: string;
    nome_exibicao?: string | null;
    telefone?: string | null;
    data_nascimento?: string | null;
    moeda?: string;
    fuso?: string;
    onboarding_concluido?: boolean;
  }): Observable<UsuarioConta> {
    return this.http.patch<UsuarioConta>(`${this.baseUrl}/usuarios/me/perfil`, payload);
  }

  alterarMinhaSenha(payload: {
    senha_atual: string;
    nova_senha: string;
  }): Observable<MensagemResponse> {
    return this.http.post<MensagemResponse>(
      `${this.baseUrl}/usuarios/me/alterar-senha`,
      payload
    );
  }

  trocarPlano(codigo_plano: 'FREE' | 'PRO'): Observable<UsuarioConta> {
    return this.http.post<UsuarioConta>(`${this.baseUrl}/usuarios/me/plano`, {
      codigo_plano,
    });
  }

  exportarMeusDados(): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(
      `${this.baseUrl}/usuarios/me/exportar-dados`
    );
  }

  excluirMinhaConta(senha: string): Observable<void> {
    return this.http.post<void>(`${this.baseUrl}/usuarios/me/excluir-conta`, { senha });
  }

  // --- Fontes de Renda (Fixa & Variável) ---
  obterResumoRendas(): Observable<RendaResumo> {
    return this.http.get<RendaResumo>(`${this.baseUrl}/rendas`);
  }

  criarRenda(payload: {
    descricao: string;
    valor: number;
    tipo: TipoRenda;
    dia_recebimento: number;
    data_inicio: string;
    data_fim?: string | null;
    ativo: boolean;
  }): Observable<Renda> {
    return this.http.post<Renda>(`${this.baseUrl}/rendas`, payload);
  }

  atualizarRenda(
    id: number,
    payload: Partial<{
      descricao: string;
      valor: number;
      tipo: TipoRenda;
      dia_recebimento: number;
      data_inicio: string;
      data_fim: string | null;
      ativo: boolean;
    }>
  ): Observable<Renda> {
    return this.http.patch<Renda>(`${this.baseUrl}/rendas/${id}`, payload);
  }

  deletarRenda(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/rendas/${id}`);
  }

  // Categorias
  listarCategorias(): Observable<Categoria[]> {
    return this.http.get<Categoria[]>(`${this.baseUrl}/categorias`);
  }

  criarCategoria(payload: { nome: string; icone?: string }): Observable<Categoria> {
    return this.http.post<Categoria>(`${this.baseUrl}/categorias`, payload);
  }

  // Constantes / Perfil Financeiro (Recorrentes Fixos)
  listarRecorrentes(): Observable<LancamentoRecorrente[]> {
    return this.http.get<LancamentoRecorrente[]>(`${this.baseUrl}/recorrentes`);
  }

  criarRecorrente(payload: {
    descricao: string;
    valor: number;
    dia_vencimento: number;
    tipo: TipoTransacao;
    categoria_id: number;
    cartao_credito_id: number | null;
    data_inicio: string;
  }): Observable<LancamentoRecorrente> {
    return this.http.post<LancamentoRecorrente>(`${this.baseUrl}/recorrentes`, payload);
  }

  atualizarRecorrente(
    id: number,
    payload: Partial<{
      descricao: string;
      valor: number;
      dia_vencimento: number;
      tipo: TipoTransacao;
      categoria_id: number;
      cartao_credito_id: number | null;
    }>
  ): Observable<LancamentoRecorrente> {
    return this.http.patch<LancamentoRecorrente>(
      `${this.baseUrl}/recorrentes/${id}`,
      payload
    );
  }

  deletarRecorrente(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/recorrentes/${id}`);
  }

  // Cartões
  listarCartoes(): Observable<CartaoCredito[]> {
    return this.http.get<CartaoCredito[]>(`${this.baseUrl}/cartoes`);
  }

  criarCartao(payload: {
    nome: string;
    limite_total: number;
    dia_fechamento: number;
    dia_vencimento: number;
  }): Observable<CartaoCredito> {
    return this.http.post<CartaoCredito>(`${this.baseUrl}/cartoes`, payload);
  }

  atualizarCartao(
    id: number,
    payload: Partial<{
      nome: string;
      limite_total: number;
      dia_fechamento: number;
      dia_vencimento: number;
    }>
  ): Observable<CartaoCredito> {
    return this.http.patch<CartaoCredito>(`${this.baseUrl}/cartoes/${id}`, payload);
  }

  deletarCartao(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/cartoes/${id}`);
  }

  // Transações (à vista e parceladas)
  listarTransacoes(filtros: {
    mes?: number;
    ano?: number;
    tipo?: string;
    categoria_id?: number;
  }): Observable<Transacao[]> {
    let params = new HttpParams();
    if (filtros.mes) params = params.set('mes', filtros.mes);
    if (filtros.ano) params = params.set('ano', filtros.ano);
    if (filtros.tipo) params = params.set('tipo', filtros.tipo);
    if (filtros.categoria_id) params = params.set('categoria_id', filtros.categoria_id);
    return this.http.get<Transacao[]>(`${this.baseUrl}/transacoes`, { params });
  }

  criarTransacao(payload: {
    descricao: string;
    valor: number;
    data_competencia: string;
    tipo: TipoTransacao;
    categoria_id: number;
    cartao_credito_id: number | null;
    efetivada: boolean;
    total_parcelas: number;
    parcela_inicial: number;
  }): Observable<Transacao> {
    return this.http.post<Transacao>(`${this.baseUrl}/transacoes`, payload);
  }

  atualizarTransacao(
    id: number,
    payload: Partial<{
      descricao: string;
      valor: number;
      data_competencia: string;
      tipo: TipoTransacao;
      categoria_id: number;
      cartao_credito_id: number | null;
    }>
  ): Observable<Transacao> {
    return this.http.patch<Transacao>(`${this.baseUrl}/transacoes/${id}`, payload);
  }

  deletarTransacao(id: number, excluirTodasParcelas = false): Observable<void> {
    const params = new HttpParams().set('excluir_todas_parcelas', excluirTodasParcelas);
    return this.http.delete<void>(`${this.baseUrl}/transacoes/${id}`, { params });
  }

  importarExtratoCsv(payload: {
    conteudo_csv?: string;
    conteudo_pdf_base64?: string;
    nome_arquivo?: string;
    modo_importacao: 'AUTO' | 'CONTA_CORRENTE' | 'FATURA_CARTAO' | 'FATURA_PDF';
    cartao_credito_id: number | null;
    regra_ultimo_dia_credito_proximo_mes: boolean;
    ignorar_fatura_cartao_no_extrato: boolean;
    ignorar_duplicados: boolean;
  }): Observable<ImportacaoExtratoCsvResponse> {
    return this.http.post<ImportacaoExtratoCsvResponse>(
      `${this.baseUrl}/transacoes/importar-csv`,
      payload
    );
  }

  // Relatório Mensal, Gráficos e Sugestões
  obterRelatorioMensal(mes: number, ano: number): Observable<RelatorioMensalResponse> {
    const params = new HttpParams().set('mes', mes).set('ano', ano);
    return this.http.get<RelatorioMensalResponse>(`${this.baseUrl}/relatorios/mensal`, {
      params,
    });
  }

  // Empréstimos
  listarEmprestimos(): Observable<Emprestimo[]> {
    return this.http.get<Emprestimo[]>(`${this.baseUrl}/emprestimos/`);
  }

  criarEmprestimo(payload: {
    descricao: string;
    instituicao: string;
    valor_liberado?: number | null;
    saldo_devedor_inicial?: number | null;
    saldo_devedor_atual?: number | null;
    taxa_juros_mensal: number;
    taxa_juros_anual?: number | null;
    cet_mensal?: number | null;
    cet_anual?: number | null;
    prazo_total: number;
    parcelas_pagas: number;
    valor_parcela?: number | null;
    dia_vencimento: number;
    descontado_em_folha: boolean;
    data_contratacao: string;
    data_proxima_parcela?: string | null;
  }): Observable<Emprestimo> {
    return this.http.post<Emprestimo>(`${this.baseUrl}/emprestimos/`, payload);
  }

  atualizarEmprestimo(
    id: number,
    payload: Partial<{
      descricao: string;
      instituicao: string;
      valor_liberado: number | null;
      saldo_devedor_inicial: number | null;
      saldo_devedor_atual: number | null;
      taxa_juros_mensal: number;
      taxa_juros_anual: number | null;
      cet_mensal: number | null;
      cet_anual: number | null;
      prazo_total: number;
      parcelas_pagas: number;
      valor_parcela: number | null;
      dia_vencimento: number;
      descontado_em_folha: boolean;
      data_contratacao: string;
      data_proxima_parcela: string | null;
      recalcular_automaticamente: boolean;
    }>
  ): Observable<Emprestimo> {
    return this.http.patch<Emprestimo>(`${this.baseUrl}/emprestimos/${id}`, payload);
  }

  pagarParcelaEmprestimo(id: number): Observable<Emprestimo> {
    return this.http.post<Emprestimo>(`${this.baseUrl}/emprestimos/${id}/pagar-parcela`, {});
  }

  deletarEmprestimo(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/emprestimos/${id}`);
  }
}
