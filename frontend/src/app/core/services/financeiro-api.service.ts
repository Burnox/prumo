import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

export type TipoTransacao = 'RECEITA' | 'DESPESA_FIXA' | 'DESPESA_VARIAVEL';
export type NaturezaRubrica = 'RENDIMENTO' | 'DESCONTO' | 'INFO_ADICIONAL';

export interface RubricaContracheque {
  id: number;
  descricao: string;
  natureza: NaturezaRubrica;
  valor: number;
  ordem: number;
  ativo: boolean;
}

export interface ContrachequeResumo {
  salario_bruto: number;
  total_descontos: number;
  salario_liquido: number;
  dia_pagamento: number;
  rendimentos: RubricaContracheque[];
  descontos: RubricaContracheque[];
  informacoes_adicionais: RubricaContracheque[];
}

export interface Categoria {
  id: number;
  nome: string;
  icone: string | null;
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
  saldo_devedor_inicial: number;
  saldo_devedor_atual: number;
  taxa_juros_mensal: number;
  prazo_total: number;
  parcelas_pagas: number;
  parcelas_restantes: number;
  parcela_atual_numero: number;
  percentual_concluido: number;
  valor_parcela: number;
  dia_vencimento: number;
  descontado_em_folha: boolean;
  data_contratacao: string;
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
  private readonly baseUrl = 'http://localhost:8020/api/v1';

  // Contracheque SouGov
  obterContracheque(): Observable<ContrachequeResumo> {
    return this.http.get<ContrachequeResumo>(`${this.baseUrl}/contracheque`);
  }

  criarRubricaContracheque(payload: {
    descricao: string;
    natureza: NaturezaRubrica;
    valor: number;
    ordem?: number;
  }): Observable<RubricaContracheque> {
    return this.http.post<RubricaContracheque>(
      `${this.baseUrl}/contracheque/rubricas`,
      payload
    );
  }

  atualizarRubricaContracheque(
    id: number,
    payload: Partial<{
      descricao: string;
      natureza: NaturezaRubrica;
      valor: number;
    }>
  ): Observable<RubricaContracheque> {
    return this.http.patch<RubricaContracheque>(
      `${this.baseUrl}/contracheque/rubricas/${id}`,
      payload
    );
  }

  deletarRubricaContracheque(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/contracheque/rubricas/${id}`);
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
    saldo_devedor_inicial: number;
    saldo_devedor_atual?: number | null;
    taxa_juros_mensal: number;
    prazo_total: number;
    parcelas_pagas: number;
    valor_parcela?: number | null;
    dia_vencimento: number;
    descontado_em_folha: boolean;
    data_contratacao: string;
  }): Observable<Emprestimo> {
    return this.http.post<Emprestimo>(`${this.baseUrl}/emprestimos/`, payload);
  }

  atualizarEmprestimo(
    id: number,
    payload: Partial<{
      descricao: string;
      instituicao: string;
      saldo_devedor_inicial: number;
      saldo_devedor_atual: number;
      taxa_juros_mensal: number;
      prazo_total: number;
      parcelas_pagas: number;
      valor_parcela: number;
      dia_vencimento: number;
      descontado_em_folha: boolean;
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
