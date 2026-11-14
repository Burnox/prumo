# 🤝 HANDOFF — Prumo (Gestão Financeira Multi-usuário)

> **Como usar:** antes de trocar de modelo/IA, peça para o modelo atual atualizar este arquivo. Ao iniciar com outro modelo, diga: *"Leia o HANDOFF.md na raiz do projeto e continue de onde parou."*
>
> **Última atualização:** 2026-11-14 14:35 (-03:00)

---

## 1. Contexto do Projeto

- **Nome:** Prumo — *Caixa, Crédito & Patrimônio em Equilíbrio*
- **Repo:** https://github.com/Burnox/prumo (monorepo; branch ativa: `feat/postgres-usuarios`, branch base: `main`)
- **Stack:**
  - **Backend:** FastAPI 3.0 + SQLAlchemy 2.0 Async (`asyncpg`) + **PostgreSQL 16** + Alembic + Argon2id + PyJWT
  - **Frontend:** Angular 19 standalone + Signals + HttpInterceptor de autenticação
  - **Infra local:** Docker Compose (`prumo_db` Postgres 16 na porta `127.0.0.1:5432`, `prumo_mailpit` SMTP/Web UI em `127.0.0.1:8025`, `financa_api` na porta `8020`, `financa_web` na porta `4200`)
- **Arquitetura multiusuário e segurança:**
  - Todas as tabelas de dados do usuário (`cartoes_credito`, `faturas_cartao`, `transacoes`, `lancamentos_recorrentes`, `emprestimos`, `rendas`, `importacoes`) possuem `usuario_id UUID NOT NULL` e políticas de **Row-Level Security (RLS)** ativas no PostgreSQL usando `current_setting('app.usuario_id', true)::uuid` com o papel restrito `prumo_app`.
  - Defesa em profundidade: além do RLS no banco, `BaseRepository` e os repositórios especializados filtram explicitamente por `usuario_id`.
- **Regra de negócio central:**
  - **🏦 Gasto Mensal (Caixa)** = Débito/PIX do mês + **fatura do cartão do mês anterior** (paga neste mês)
  - **💳 Compras no Crédito** = detalhe item a item das compras no cartão feitas no mês selecionado (paga no mês seguinte)
  - **💰 Minha Renda (`rendas`)** = substituiu o antigo módulo de Contracheque; suporta rendas `FIXA` (sincronizadas automaticamente na receita mensal via `origem_renda_id`) e `VARIAVEL` (informativa).
  - **💎 Planos (`FREE` vs `PRO`):** `FREE` permite até 1 cartão de crédito e 5 importações/mês; `PRO` libera cartões e importações ilimitadas + Simulador de Amortização Price.

---

## 2. ✅ O que já foi feito

| # | Entrega | Arquivos principais |
|---|---------|---------------------|
| 1 | Menu lateral retrátil (sidebar), separação **Gasto Mensal (Caixa)** vs **Compras no Crédito** e identidade visual **Prumo** | `frontend/src/app/app.component.ts`, `frontend/src/styles.css` |
| 2 | **Fase 0 & 1 — PostgreSQL 16 + Alembic Baseline (`0001`):** backup do SQLite (`backups/backup_pre_postgres.db`), export do contracheque (`backups/contracheque_export.json`), serviço `db` no `docker-compose.yml` e cópia integral dos dados legados | `docker-compose.yml`, `backend/alembic/versions/0001_*.py`, `backend/scripts/copiar_sqlite_para_postgres.py` |
| 3 | **Fase 2 & 6 — Migração Multiusuário (`0002`) + Migração do Dono & RLS (`0003`):** criação de `usuarios`, `perfis`, `refresh_tokens`, `tokens_conta`, `planos`, `assinaturas`, `rendas`, `importacoes`; conversão da recorrência de salário para `rendas` (`Salário Líquido`, `R$ 6.468,66`, `FIXA`, dia 5); remoção de `rubricas_contracheque`; ativação de RLS e role `prumo_app` | `backend/alembic/versions/0002_multiusuario.py`, `backend/alembic/versions/0003_migracao_dono_e_rls.py`, `backend/app/models/` |
| 4 | **Fase 3, 4 & 5 — Autenticação, Renda, Planos e Isolamento no Backend:** registro público, verificação obrigatória de e-mail via Mailpit/SMTP, login com Argon2 + JWT + cookie httpOnly de refresh rotacionado, recuperação de senha, CRUD de `/rendas`, limites `PlanoService` (`FREE` vs `PRO`), exportação JSON e exclusão de conta (LGPD) | `backend/app/core/{config,security,ratelimit,deps}.py`, `backend/app/routers/{auth,usuarios,financeiro,emprestimos}.py`, `backend/app/services/{email_service,plano_service,financeiro_service}.py` |
| 5 | **Fase 7 — Frontend Multiusuário:** tela de Login / Criar Conta / Confirmar E-mail / Recuperar Senha (com atalho de 1 clique em dev), interceptor JWT (`app.config.ts`), nova página **💰 Minha Renda** (Fixa & Variável) e nova página **👤 Minha Conta & Plano** (perfil, cartões vinculados, troca de plano `FREE`/`PRO`, exportação/exclusão LGPD) | `frontend/src/app/app.config.ts`, `frontend/src/app/core/services/financeiro-api.service.ts`, `frontend/src/app/app.component.ts`, `frontend/src/styles.css` |
| 6 | **Fase 8 — Verificação Ponta a Ponta:** testados login do dono (`bruno@prumo.app`), paridade exata do relatório mensal (`Out/2026`), registro de 2º usuário com captura no Mailpit, isolamento zero-leak entre contas (RLS + repositórios), bloqueio 403 do 2º cartão no plano `FREE` e exclusão LGPD | API + Postgres + Angular |

---

## 3. 🔑 Credenciais Locais de Desenvolvimento

- **Conta Principal (Dono dos dados migrados — Plano PRO):**
  - **E-mail:** `bruno@prumo.app`
  - **Senha:** `Prumo@2026!`
  - *(Na tela de login há também o botão rápido `"⚡ Entrar com Conta Principal (Bruno)"`)*
- **Caixa de E-mail Local (Mailpit):**
  - **Web UI:** `http://localhost:8025` (captura todos os e-mails de verificação de conta e recuperação de senha)

---

## 4. 🚧 Próximos Passos / Backlog Futuro

- [ ] Fazer merge da branch `feat/postgres-usuarios` na `main` quando desejar oficializar e fazer `git push origin main`
- [ ] Login social com Google OAuth (`usuarios.senha_hash` já é anulável para suportar contas OAuth)
- [ ] Integração de gateway de pagamento real (Stripe / Mercado Pago / Asaas) para o plano `PRO` (a coluna `assinaturas.provedor_ref` já está pronta)
- [ ] Testes automatizados (`pytest` no backend e testes de componentes no frontend)

---

## 5. Comandos Úteis

```bash
docker compose ps                              # status dos 4 containers (db, mailpit, api, frontend)
docker compose up -d --build                   # subir/reconstruir tudo
docker logs --tail 50 financa_api              # logs da API e migrações Alembic
docker logs --tail 50 financa_web              # build do Angular
git status -s && git log --oneline -n 5
```
