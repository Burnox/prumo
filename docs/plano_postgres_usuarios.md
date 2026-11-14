# 🗺️ Plano — PostgreSQL + Contas de Usuário + Renda (Prumo)

> Objetivo: sair do SQLite single-user para **PostgreSQL multiusuário**, com **conta de usuário**, **renda informada pelo usuário** (substitui o Contracheque) e **cartões/dados pertencentes a cada conta**, preparando terreno para **planos**.

---

## 1. Decisões de arquitetura (e sugestões minhas)

| Tema | Decisão proposta | Por quê |
|---|---|---|
| Banco | **PostgreSQL 16** (`asyncpg`) + **Alembic** | Multiusuário, `NUMERIC` exato, RLS, migrações versionadas |
| Isolamento | `usuario_id` em **todas** as tabelas de dados + filtro obrigatório nos repositórios + **RLS** como 2ª camada | Um esquecimento de filtro não pode vazar dados entre contas |
| Auth | E-mail + senha (**Argon2**), **JWT access curto (15 min)** + **refresh token** em cookie `httpOnly` (rotacionado e salvo no banco) | Seguro para SPA; permite logout/revogação |
| Contracheque | **Removido.** Substituído por **Renda** (fixa e/ou variável) | Simplifica e serve a qualquer usuário (CLT, autônomo, servidor) |
| Cartões | `cartoes_credito.usuario_id` — pertencem à conta | Pedido do usuário |
| Categorias | **Padrão do sistema** (`usuario_id NULL`, `sistema=true`) + **personalizadas por usuário** | Evita duplicar 9 categorias por conta e permite customizar |
| Planos | Tabelas `planos` + `assinaturas` com **limites** (ex.: nº de cartões, importações/mês) e checagem num único ponto (`PlanoService`) | Preparado agora, cobrança (Stripe/Mercado Pago) depois |
| PKs | `BIGINT` identity nas tabelas; **UUID** só em `usuarios.id` | UUID evita enumeração de usuários na API |
| Enums | `String` + `CHECK` (não enum nativo do PG) | Alembic e novos valores ficam muito mais simples |
| Empréstimo consignado | Mantém flag `descontado_em_folha`, renomeada na UI para "já descontado da minha renda líquida" | Sem contracheque, a renda informada já é líquida |

### 💡 Sugestões extras
1. **Onboarding em 3 passos** no primeiro login: (1) renda, (2) cartões, (3) categorias padrão.
2. **Renda com múltiplas fontes** (ex.: salário + freelance), cada uma `FIXA` ou `VARIAVEL`; só as fixas são materializadas todo mês.
3. **Verificação de e-mail** e **reset de senha** (token de uso único) antes de abrir cadastro público.
4. **LGPD:** endpoints de **exportar meus dados (JSON)** e **excluir minha conta** (cascade).
5. **Auditoria leve:** `criado_em`/`atualizado_em` em todas as tabelas.
6. **Rate limit** em `/auth/login` e `/auth/register`.
7. **`.env` + `.env.example`**; segredos nunca no `docker-compose.yml`.

---

## 2. Modelo de dados (atual → novo)

### 2.1 Mapa de tabelas

| Tabela atual | Destino | Mudanças |
|---|---|---|
| — | **`usuarios`** *(nova)* | id UUID, nome, email (único, lower), senha_hash, ativo, email_verificado, criado_em |
| — | **`perfis`** *(nova, 1:1)* | usuario_id, nome_exibicao, data_nascimento?, telefone?, moeda=`BRL`, fuso=`America/Sao_Paulo`, onboarding_concluido |
| — | **`refresh_tokens`** *(nova)* | id, usuario_id, token_hash, expira_em, revogado_em, user_agent |
| — | **`planos`** *(nova)* | id, codigo (`FREE`, `PRO`), nome, preco_mensal, limites JSONB (`max_cartoes`, `max_importacoes_mes`…) |
| — | **`assinaturas`** *(nova)* | id, usuario_id, plano_id, status, inicio, fim, provedor_ref |
| — | **`rendas`** *(nova — substitui contracheque)* | id, usuario_id, descricao, valor, tipo (`FIXA`/`VARIAVEL`), dia_recebimento, data_inicio, data_fim?, ativo |
| `categorias` | `categorias` | + `usuario_id` (NULL = sistema), + `sistema`; unique (`usuario_id`,`nome`) em vez de `nome` global |
| `cartoes_credito` | `cartoes_credito` | + `usuario_id` NOT NULL (FK CASCADE) |
| `faturas_cartao` | `faturas_cartao` | + `usuario_id`; manter unique (`cartao_id`,`mes`,`ano`) |
| `transacoes` | `transacoes` | + `usuario_id`; índice composto (`usuario_id`,`data_competencia`); + `origem_renda_id` (FK→`rendas`) |
| `lancamentos_recorrentes` | `lancamentos_recorrentes` | + `usuario_id`; **passa a conter só despesas fixas** (a receita fixa vem de `rendas`) |
| `emprestimos` | `emprestimos` | + `usuario_id` |
| `rubricas_contracheque` | ❌ **removida** | Dados atuais exportados em JSON antes do drop |

### 2.2 Regras de integridade
- Toda FK entre tabelas de dados deve ser do **mesmo `usuario_id`** (validado no service; opcionalmente FK composta `(id, usuario_id)`).
- `ON DELETE CASCADE` de `usuarios` → todos os dados (exclusão de conta LGPD).
- `NUMERIC(12,2)` mantido para valores monetários.

### 2.3 Row-Level Security (2ª camada)
```sql
ALTER TABLE transacoes ENABLE ROW LEVEL SECURITY;
CREATE POLICY isolamento ON transacoes
  USING (usuario_id = current_setting('app.usuario_id')::uuid);
```
A dependency `get_db` executa `SET LOCAL app.usuario_id = '<uuid>'` por requisição. Aplicado em todas as tabelas com `usuario_id`.

---

## 3. Fases de implementação

### Fase 0 — Preparação *(0,5 dia)*
- [ ] Backup do `data/financa.db` (fora do git).
- [ ] Criar branch `feat/postgres-usuarios`.
- [ ] Exportar o contracheque atual para `backups/contracheque.json` (histórico).

### Fase 1 — Infra PostgreSQL + Alembic *(1 dia)*
- [ ] `docker-compose.yml`: serviço `db` (`postgres:16-alpine`, volume `pgdata`, `healthcheck pg_isready`), `api` com `depends_on: db: condition: service_healthy`.
- [ ] `.env.example` com `POSTGRES_*`, `DATABASE_URL=postgresql+asyncpg://…`, `JWT_SECRET`, `JWT_EXPIRE_MIN`.
- [ ] `requirements.txt`: + `asyncpg`, `alembic`, `argon2-cffi`, `python-jose[cryptography]` (ou `pyjwt`), `email-validator`; remover `aiosqlite` ao final.
- [ ] `core/database.py`: remover PRAGMAs e `connect_args` do SQLite; `pool_size`, `pool_pre_ping=True`.
- [ ] Inicializar Alembic (`alembic init -t async`), apontar para `Base.metadata`.
- [ ] **Remover** de `main.py`: `create_all`, os `ALTER TABLE ... try/except` e o `DELETE/UPDATE` de consignados (vira migração/Service).
- **Aceite:** `docker compose up` sobe API conectada ao Postgres; `alembic upgrade head` roda sem erro.

### Fase 2 — Schema multiusuário *(1,5 dia)*
- [ ] Models novos: `Usuario`, `Perfil`, `RefreshToken`, `Plano`, `Assinatura`, `Renda`.
- [ ] Adicionar `usuario_id` aos models existentes (§2.1) + `Mixin` `TimestampMixin`/`UsuarioMixin`.
- [ ] Trocar `Enum(...)` por `String + CheckConstraint`.
- [ ] Migração Alembic `0001_schema_inicial` (já com índices e RLS).
- [ ] Remover `models/contracheque.py`, `schemas/contracheque.py` e rotas `/contracheque*`.
- **Aceite:** migração aplica do zero em banco vazio; `\d` mostra FKs, índices e policies.

### Fase 3 — Autenticação e contas *(2 dias)*
- [ ] `routers/auth.py`: `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `GET /auth/me`.
- [ ] `routers/usuarios.py`: `GET/PATCH /usuarios/me` (perfil), `POST /usuarios/me/senha`, `GET /usuarios/me/exportar`, `DELETE /usuarios/me`.
- [ ] `core/security.py`: hash Argon2, emissão/validação JWT, rotação de refresh token.
- [ ] Dependency `get_usuario_atual` → injeta `usuario_id` e faz `SET LOCAL app.usuario_id`.
- [ ] **Todos** os routers existentes passam a exigir `get_usuario_atual`.
- [ ] No cadastro: criar `perfil`, assinatura `FREE`, (categorias padrão são do sistema, não duplicam).
- [ ] Rate limit em login/registro.
- **Aceite:** usuário A não acessa nem lista dados do B (teste automatizado); token expirado → 401; refresh funciona.

### Fase 4 — Repositórios e services com escopo de usuário *(2 dias)*
- [ ] `BaseRepository` recebe `usuario_id` e aplica `WHERE usuario_id = :id` em **toda** query (`get_by_id`, `list_all`, `update`, `delete`).
- [ ] Ajustar `FinanceiroService`, `EmprestimoService`, facades: construtor recebe `usuario_id`.
- [ ] `sincronizar_competencia`: materializar **`rendas` FIXAS ativas** como `RECEITA` (substitui o sync de salário do contracheque); manter materialização de despesas fixas e parcelas de empréstimo.
- [ ] Remover `sincronizar_salario_contracheque`, `obter_resumo_contracheque` e a vinculação de "Salário Recebido" ao recorrente id 14 → passa a usar `origem_renda_id`.
- [ ] `seed_dados_iniciais` → **apenas** categorias do sistema e planos (`FREE`/`PRO`). Sem dados pessoais hard-coded (salário, rubricas, cartões Nubank/Itaú, empréstimo).
- [ ] `PlanoService.verificar_limite(usuario, recurso)` chamado ao criar cartão e ao importar extrato.
- **Aceite:** relatório mensal idêntico ao atual para os dados do dono; criar cartão acima do limite do plano → 403.

### Fase 5 — API de Renda *(0,5 dia)*
- [ ] `routers/rendas.py`: `GET/POST /rendas`, `PATCH/DELETE /rendas/{id}`.
- [ ] Schemas `RendaCreate/Read/Update` (valor > 0, `dia_recebimento` 1–31).
- [ ] Ao criar/editar renda FIXA: sincronizar competência atual e futuras (como o sync de salário atual).
- **Aceite:** renda fixa de R$ 6.468,66 dia 5 aparece como receita em todos os meses.

### Fase 6 — Migração dos dados do SQLite *(1 dia)*
Script one-shot `scripts/migrar_sqlite_para_postgres.py`:
1. Cria o **usuário dono** (e-mail/senha informados por argumento) + perfil + assinatura.
2. Copia `categorias`, `cartoes_credito`, `faturas_cartao`, `lancamentos_recorrentes`, `emprestimos`, `transacoes` atribuindo `usuario_id` do dono e **preservando IDs** (depois `setval` nas sequences).
3. **Contracheque → Renda:** cria `rendas` FIXA com o líquido atual (R$ 6.468,66, dia 5); remove o recorrente "Salário Líquido (Contracheque)" (id 14) e aponta suas transações para `origem_renda_id`; transações "Salário Recebido" importadas permanecem.
4. Valida totais: contagem por tabela e soma de `transacoes.valor` por mês iguais ao SQLite.
- [ ] Rodar em dry-run e comparar `GET /relatorios/mensal` de set/out/nov-2026 antes × depois.
- **Aceite:** relatórios idênticos; nenhuma linha perdida.

### Fase 7 — Frontend: auth, perfil e renda *(2,5 dias)*
- [ ] Ativar **Angular Router** (hoje `app.routes.ts` está vazio) e quebrar o `AppComponent` monolítico em páginas lazy: `login`, `registro`, `onboarding`, `dashboard`, `gasto-mensal`, `credito`, `renda`, `cartoes`, `emprestimos`, `perfil`.
- [ ] `AuthService` (signals), **HTTP interceptor** (anexa token, trata 401 com refresh), **guard** de rotas.
- [ ] Remover página/menu **Contracheque**; adicionar **💰 Renda** (CRUD de fontes fixas/variáveis) e **👤 Perfil** (dados, senha, exportar, excluir conta).
- [ ] Onboarding (renda → cartões → pronto) no primeiro acesso.
- [ ] Mover URL da API para `environment.ts`.
- [ ] Sidebar: nome/avatar do usuário + botão sair; mostrar plano atual.
- [ ] Estados de limite do plano ("Upgrade") ao bater 403 de plano.
- **Aceite:** fluxo cadastro → onboarding → dashboard funciona; refresh de página mantém sessão.

### Fase 8 — Testes, segurança e documentação *(1,5 dia)*
- [ ] `pytest` + banco Postgres de teste (docker): isolamento entre usuários, relatório mensal, sync de renda, limites de plano.
- [ ] Teste de RLS: query sem `app.usuario_id` retorna 0 linhas.
- [ ] Headers/CORS restritos (sair de `allow_origins=["*"]`).
- [ ] Atualizar `README.md`, `.env.example` e `HANDOFF.md`.
- [ ] Backup automático do Postgres (`pg_dump` agendado) documentado.

**Estimativa total:** ~12 dias de trabalho focado.

---

## 4. Ordem recomendada e pontos de corte

```mermaid
flowchart LR
  F0[Fase 0\nBackup] --> F1[Fase 1\nPostgres+Alembic]
  F1 --> F2[Fase 2\nSchema]
  F2 --> F3[Fase 3\nAuth]
  F3 --> F4[Fase 4\nRepos/Services]
  F4 --> F5[Fase 5\nRenda API]
  F5 --> F6[Fase 6\nMigrar dados]
  F6 --> F7[Fase 7\nFrontend]
  F7 --> F8[Fase 8\nTestes/Docs]
```

- **Entrega parcial segura:** Fases 0–2 já colocam o Postgres no ar (ainda monousuário, com o usuário dono fixo).
- **Fases 3–6** devem ser feitas juntas no backend antes de mexer no front.

---

## 5. Riscos e mitigação

| Risco | Mitigação |
|---|---|
| Vazamento entre usuários por query sem filtro | `BaseRepository` com escopo obrigatório + RLS + testes de isolamento |
| Perda/alteração de dados na migração | Backup, dry-run, validação de totais por mês |
| Relatórios divergentes após remover contracheque | Comparar JSON do relatório antes × depois (set/out/nov-2026) |
| Sequences do Postgres desalinhadas após copiar IDs | `SELECT setval(...)` para cada tabela |
| `AppComponent` gigante dificulta o trabalho | Fase 7 quebra em páginas antes de adicionar auth |
| Dados financeiros sensíveis | TLS em produção, Argon2, segredos em `.env`, backups criptografados |

---

## 6. Decisões confirmadas (2026-11-14)

| # | Decisão |
|---|---|
| 1 | Renda variável **não** entra automaticamente; só a **fixa** é materializada todo mês |
| 2 | Cadastro **aberto ao público** → rate limit e proteção anti-abuso obrigatórios (Fase 3) |
| 3 | **Verificação de e-mail obrigatória** → login só após confirmar. Local: container **Mailpit** (SMTP de teste, UI em `localhost:8025`). Futuro grátis: Resend (3k e-mails/mês) ou SMTP do provedor |
| 4 | Planos: `FREE` = 1 cartão + 5 importações/mês; `PRO` = ilimitado + simulador de amortização |
| 5 | Login com Google: **fora do escopo agora** (deixar o schema pronto: `usuarios.senha_hash` anulável + futura tabela `identidades`) |
| 6 | Hospedagem: **rodar local por ora**; manter tudo 12-factor (config por env) para migrar depois. Opções gratuitas quando decidir: Neon/Supabase (Postgres) + Render/Fly/Railway (API) |

## 7. Status de execução

- [x] **Fase 0** — backup (`backups/backup_pre_postgres.db`), export do contracheque (`backups/contracheque_export.json`), branch `feat/postgres-usuarios`
- [x] **Fase 1** — Postgres 16 no Docker, Alembic (baseline `0001`), `DATABASE_URL`, remoção do `create_all`/`ALTER TABLE` do `main.py`, script `scripts/copiar_sqlite_para_postgres.py` (contagens conferidas ✅)
- [ ] Fase 2 em diante

> Observação: a "entrega parcial segura" é a **Fase 1** (Postgres no ar, app idêntico, monousuário). A Fase 2 (`usuario_id` NOT NULL) só volta a funcionar junto com as Fases 3–4, então elas serão feitas em sequência.
