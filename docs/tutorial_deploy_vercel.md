# 🚀 Guia Completo: Colocando o Prumo no Ar na Vercel (do Zero à Produção)

Este guia foi escrito para quem **nunca usou ou configurou a Vercel antes**. Tudo o que precisava ser adaptado no código do **Prumo** (Angular + FastAPI + PostgreSQL) já foi preparado — agora basta seguir os passos abaixo na ordem.

---

## 1. O que é a Vercel e como o seu projeto vai rodar lá?

A **Vercel** é uma plataforma de hospedagem em nuvem que publica aplicações Web automaticamente a partir do seu repositório no GitHub, com **HTTPS (cadeado verde) grátis**, **CDN global** e **deploy contínuo** (toda vez que você der `git push`, o site atualiza sozinho).

Neste projeto, configuramos uma arquitetura **Full-Stack unificada no mesmo domínio** (`https://seu-projeto.vercel.app`):

1. **Frontend (Angular 18)**: a Vercel executa o build do Angular (`cd frontend && npm install && npm run build`) e distribui os arquivos estáticos diretamente pela CDN (`frontend/dist/financa-web/browser`).
2. **Backend (FastAPI Python)**: qualquer chamada para `/api/...` é redirecionada automaticamente (via [`vercel.json`](../vercel.json)) para uma **Serverless Function Python** em [`api/index.py`](../api/index.py).
   - Como Frontend e Backend ficam no **mesmo domínio**, não há problemas de CORS e os cookies de autenticação (`httpOnly` / `Secure`) funcionam nativamente em qualquer navegador.
3. **Banco de Dados (PostgreSQL Serverless — Neon)**: dentro da própria Vercel (aba **Storage**), você cria um banco PostgreSQL gerenciado pelo **Neon Postgres** (com plano gratuito *Free Tier*) e conecta ao seu projeto.
   - No **primeiro acesso** à API na nuvem, o Prumo detecta automaticamente que o banco está vazio e executa as migrações do **Alembic** (`0001` a `0004`), criando todas as tabelas, categorias, planos (`FREE` e `PRO`) e a sua conta principal já verificada!

---

## 2. O que já foi preparado no código para a Vercel

- [`vercel.json`](../vercel.json): instrui a Vercel a compilar o Angular, empacotar `backend/**` junto com `api/index.py` e rotear `/api/(.*)` para o FastAPI e o restante para o `index.html`.
- [`api/index.py`](../api/index.py) e [`requirements.txt`](../requirements.txt): ponto de entrada Python e lista de dependências para o runtime da Vercel.
- [`.vercelignore`](../.vercelignore): impede o envio de bancos SQLite locais (`data/`), backups (`backups/`) e `node_modules/` pesados no deploy.
- [`backend/app/core/database.py`](../backend/app/core/database.py) e [`backend/alembic/env.py`](../backend/alembic/env.py): normalizam URLs do Neon (`postgres://` → `postgresql+asyncpg://`), aplicam `ssl="require"`, desativam cache de statements para o pooler PgBouncer e usam `NullPool` em ambiente serverless.
- [`backend/app/main.py`](../backend/app/main.py): executa `garantir_banco_migrado()` de forma segura com `pg_advisory_xact_lock` no primeiro acesso caso o banco ainda não esteja na revisão `0004`.
- [`backend/app/core/config.py`](../backend/app/core/config.py), [`backend/app/routers/auth.py`](../backend/app/routers/auth.py) e [`backend/app/services/email_service.py`](../backend/app/services/email_service.py): suporte automático à URL da Vercel (`VERCEL_PROJECT_PRODUCTION_URL` / `VERCEL_URL`) e à variável `REQUIRE_EMAIL_VERIFICATION` para permitir novos cadastros mesmo se você ainda não configurar um servidor de e-mail (SMTP).
- [`frontend/src/app/core/config/api.config.ts`](../frontend/src/app/core/config/api.config.ts) e [`frontend/src/app/app.component.ts`](../frontend/src/app/app.component.ts): em produção o frontend passa a chamar `/api/v1` no mesmo domínio e oculta o botão de login rápido local e o link do Mailpit.

---

## 3. Passo 1 — Enviar o projeto atualizado para o GitHub (`main`)

Atualmente o repositório remoto `https://github.com/Burnox/prumo` está com o código novo na branch `feat/postgres-usuarios`, enquanto a `main` está desatualizada. Como a Vercel publica por padrão a branch `main`, vamos consolidar tudo nela e enviar ao GitHub.

No terminal, na raiz do projeto (`/home/brunouchoa/financa`), execute:

```bash
# 1. Confirme tudo que foi alterado e salve um commit na branch atual
git status
git add .
git commit -m "feat: modulo completo de emprestimos, descoberta de saldo e configuracao Vercel"

# 2. Envie a branch atual e atualize a main com tudo
git push origin feat/postgres-usuarios
git checkout main
git merge feat/postgres-usuarios
git push origin main

# (Opcional) Volte para feat/postgres-usuarios se preferir continuar trabalhando nela
git checkout feat/postgres-usuarios
```

> ✅ Ao final desse passo, confirme no navegador em `github.com/Burnox/prumo` que os arquivos `vercel.json`, `requirements.txt` e a pasta `api/` aparecem na branch **`main`**.

---

## 4. Passo 2 — Criar sua conta na Vercel e importar o repositório

1. Acesse **[vercel.com](https://vercel.com)** e clique em **Sign Up** (ou **Log In**).
2. Escolha **Continue with GitHub** e autorize a conexão com sua conta do GitHub (`Burnox`).
   - Se a Vercel perguntar sobre permissões de repositórios, selecione **All repositories** ou marque especificamente o repositório **`prumo`**.
3. No painel inicial (*Dashboard*), clique no botão **Add New...** ➔ **Project**.
4. Na lista *Import Git Repository*, localize **`prumo`** e clique em **Import**.
5. Na tela **Configure Project**:
   - **Project Name**: escolha um nome curto (ex.: `prumo-financas` — o endereço final ficará `https://prumo-financas.vercel.app`).
   - **Root Directory**: deixe `./` (raiz do repositório).
   - **Framework Preset / Build and Output Settings**: **não precisa alterar nada**! O arquivo `vercel.json` na raiz já informa exatamente os comandos de build e o diretório de saída do Angular.
6. Clique em **Deploy**.

> 💡 **Importante:** Este **primeiro deploy** vai criar o projeto, compilar o site Angular e publicar a API, mas a API ainda aguardará o Banco de Dados (Passo 3) e a variável `JWT_SECRET` (Passo 4) antes de responder às rotas de login. É totalmente normal — vamos configurar os dois agora!

---

## 5. Passo 3 — Criar o Banco de Dados PostgreSQL dentro da Vercel (Neon Postgres)

Você **não precisa** contratar banco por fora. Vamos criar o PostgreSQL diretamente no **Marketplace da Vercel**:

1. No painel do seu projeto recém-criado na Vercel, clique na aba **Storage** (no menu superior do projeto).
2. Clique em **Create Database** (ou **Browse Marketplace**).
3. Selecione **Neon** (*Serverless Postgres*) e clique em **Install** / **Continue**.
4. Escolha a opção **Vercel-Managed Integration** (plano **Free / Hobby**, gratuito e sem cartão para uso pessoal).
5. Selecione a região do banco de dados:
   - Se disponível na lista, prefira **São Paulo, Brazil (`gru1` / `sa-east-1`)** para menor latência; caso o plano gratuito do Neon ofereça apenas EUA Leste (`iad1` / `us-east-1` ou `us-east-2`), selecione-a normalmente (funciona muito bem).
6. Dê um nome ao banco (ex.: `prumo-db`) e clique em **Create** / **Connect Project**.
7. Quando perguntar a quais ambientes conectar, mantenha marcados **Production**, **Preview** e **Development**.

> ✅ Ao conectar, a Vercel injeta automaticamente no seu projeto variáveis como `DATABASE_URL`, `DATABASE_URL_UNPOOLED` e `POSTGRES_URL`. Você **não precisa** copiar e colar a URL do banco manualmente!

---

## 6. Passo 4 — Configurar as Variáveis de Ambiente (`Environment Variables`)

Ainda no painel do seu projeto na Vercel, clique em **Settings** (menu superior) ➔ **Environment Variables** (menu lateral esquerdo).

Primeiro, gere uma chave secreta forte para o `JWT_SECRET` rodando este comando no seu terminal:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copie o código gerado e adicione as variáveis abaixo uma a uma (deixe marcados **Production** e **Preview** para todas):

| Nome da Variável (`Key`) | Valor (`Value`) | Obrigatória? | Para que serve |
| :--- | :--- | :---: | :--- |
| `ENVIRONMENT` | `production` | **Sim** | Ativa modo produção (cookies `Secure`, proteção de chaves e oculta tokens de teste). |
| `JWT_SECRET` | *(cole a chave gerada acima)* | **Sim** | Assina e protege todos os tokens JWT de login. **Obrigatória em produção!** |
| `OWNER_EMAIL` | `seu-email@dominio.com` | **Sim** | E-mail da sua conta principal criada na 1ª inicialização do banco (já vem no **Plano PRO** e verificada). |
| `OWNER_NAME` | `Bruno Uchôa` | **Sim** | Nome de exibição da sua conta principal. |
| `OWNER_PASSWORD` | `CrieUmaSenhaForte!2026` | **Sim** | Senha inicial da sua conta principal em produção (não use a senha padrão local `Prumo@2026!`). |
| `REQUIRE_EMAIL_VERIFICATION` | `false` *(ou `true` se configurar SMTP)* | Recomendada | Se `false`, novas contas criadas na tela *Criar Conta* já ficam ativas imediatamente sem precisar de servidor de e-mail. |

### (Opcional) Quer envio real de e-mails de verificação e "Esqueci minha senha"?
Se quiser deixar `REQUIRE_EMAIL_VERIFICATION=true` e enviar e-mails reais usando uma conta **Gmail** (com [Senha de App do Google](https://myaccount.google.com/apppasswords)) ou outro provedor SMTP (Resend, Brevo, Zoho):

| Variável | Exemplo (Gmail) |
| :--- | :--- |
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_STARTTLS` | `true` |
| `SMTP_USER` | `seu-email@gmail.com` |
| `SMTP_PASSWORD` | *(sua Senha de App de 16 dígitos do Google)* |
| `EMAIL_FROM` | `Prumo <seu-email@gmail.com>` |

---

## 7. Passo 5 — Republicar (`Redeploy`) e Testar no Ar!

As variáveis de ambiente adicionadas no Passo 4 só entram em vigor após um novo deploy:

1. No painel da Vercel, clique na aba **Deployments** (menu superior).
2. No deploy mais recente, clique nos **três pontinhos (`⋯`)** à direita ➔ **Redeploy**.
3. Confirme clicando em **Redeploy** (mantenha *Use existing Build Cache* desmarcado se quiser garantir build limpo) e aguarde ~1–2 minutos até aparecer **Ready**.
4. Clique em **Visit** (ou acesse `https://SEU-PROJETO.vercel.app/api/v1/health`).
   - **Observação:** Essa **primeira requisição** leva cerca de 3 a 8 segundos porque o FastAPI está criando todas as tabelas no Neon Postgres pela primeira vez. A resposta esperada é:
     ```json
     {"status":"ok","version":"3.0.0"}
     ```
5. Agora acesse **`https://SEU-PROJETO.vercel.app`**:
   - Faça login com o `OWNER_EMAIL` e `OWNER_PASSWORD` configurados no Passo 4.
   - Sua conta já estará ativa no plano **PRO** (com Simulador de Amortização Price, múltiplos cartões e importações ilimitadas)!

---

## 8. Passo 6 (Opcional) — Copiar seus dados locais atuais para o banco da Vercel

Se você quiser começar na Vercel **já com todas as suas transações, cartões, rendas e o seu empréstimo Consignado BB** que hoje estão no Docker do seu PC:

1. No painel do projeto na Vercel, vá em **Settings ➔ Environment Variables** (ou **Storage ➔ seu banco Neon ➔ .env.local**).
2. Clique para revelar e copiar o valor de **`DATABASE_URL_UNPOOLED`** (começa com `postgresql://...` e **não** tem `-pooler` no endereço).
3. No terminal do seu computador, com os containers locais rodando, execute (substituindo `COLE_AQUI_A_URL_UNPOOLED` pela URL copiada):

```bash
docker exec financa_api python -m scripts.copiar_local_para_neon "COLE_AQUI_A_URL_UNPOOLED"
```

> ⚠️ **Atenção:** Esse script sobrescreve os dados do banco Neon pelos dados do seu PostgreSQL local (preservando inclusive seu login `bruno@prumo.app` e todos os registros). Depois de rodar, confira o resumo `[OK]` para cada tabela no terminal!

---

## 9. Dicas do Dia a Dia na Vercel

- **Atualizar o site no futuro**: qualquer `git push origin main` dispara um novo deploy automático na Vercel em poucos instantes.
- **Ver logs de erro da API**: no painel da Vercel, clique na aba **Logs** (ou **Deployments ➔ selecione o deploy ➔ Functions ➔ `api/index.py`**) para ver em tempo real cada requisição Python e qualquer eventual mensagem de erro.
- **Domínio próprio (ex.: `app.seudominio.com.br`)**: vá em **Settings ➔ Domains**, adicione seu domínio e siga as 2 linhas de DNS que a Vercel mostrar. O certificado SSL é emitido automaticamente.
- **Limites do plano gratuito (Hobby)**:
  - **Vercel Hobby**: build gratuito, 100 GB de banda/mês e funções Python com timeout de 10–60s dependendo da configuração da conta (as rotas do Prumo rodam em milissegundos, exceto a 1ª migração inicial).
  - **Neon Free Tier**: 0,5 GB de armazenamento e *scale-to-zero* (se ficar alguns minutos sem ninguém acessar, o banco hiberna e acorda automaticamente em ~1 segundo na próxima requisição).
