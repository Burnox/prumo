# 💎 Prumo — Caixa, Crédito & Patrimônio em Equilíbrio

Aplicação full-stack de gestão financeira pessoal desenvolvida com **FastAPI (Python 3.12 + SQLAlchemy Async)** no backend e **Angular 19 (Signals + Standalone Components)** no frontend, totalmente conteinerizada via **Docker Compose**.

---

## ✨ Principais Diferenciais

- **Separação Inteligente entre Regime de Caixa e Competência de Crédito:**
  - **🏦 Gasto Mensal (Caixa):** Exibe todas as receitas e despesas pagas no **Débito / PIX** do mês selecionado somadas ao valor consolidado da **Fatura do Cartão do Mês Anterior** (que vence e é paga no mês atual).
  - **💳 Compras no Crédito:** Detalha item a item todas as compras realizadas no cartão de crédito naquele mês (à vista, assinaturas fixas no cartão e parcelas), com termômetro de comprometimento da renda e gráfico exclusivo por categoria.
- **📥 Importador Inteligente de Extratos (CSV) e Faturas Fechadas (PDF):**
  - Classificação automática de categorias, detecção de duplicidades, sincronização de salário e regra automática para compras no crédito realizadas no último dia do mês.
- **📄 Contracheque (Padrão SouGov):**
  - Gestão de Rendimentos, Descontos e Bases de Cálculo com sincronização automática do Salário Líquido na receita mensal.
- **🏛️ Empréstimos & Simulador de Amortização (Tabela Price):**
  - Acompanhamento de contratos em andamento (incluindo consignados descontados em folha) e simulação de amortização extraordinária (*Redução de Prazo* vs. *Redução de Prestação*).
- **📊 Diagnóstico Orçamentário (Regra 50-30-20) & Recomendações de Corte.**

---

## 🚀 Como Executar com Docker

Na raiz do projeto, execute:

```bash
docker compose up -d --build
```

- **Frontend (Prumo Web):** [http://localhost:4200](http://localhost:4200)
- **Backend API (Swagger / Docs):** [http://localhost:8020/docs](http://localhost:8020/docs)

---

## 📂 Estrutura do Repositório (Monorepo)

```text
.
├── backend/            # API FastAPI, SQLAlchemy Async, Pydantic v2 e PyPDF
├── frontend/           # SPA Angular 19 (Standalone + Signals)
├── data/               # Volume persistente do banco SQLite (ignorado no Git)
└── docker-compose.yml  # Orquestração dos serviços financa_api e financa_web
```
