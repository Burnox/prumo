# 🤝 HANDOFF — Prumo (Gestão Financeira Pessoal)

> **Como usar:** antes de trocar de modelo/IA, peça para o modelo atual atualizar este arquivo. Ao iniciar com outro modelo, diga: *"Leia o HANDOFF.md na raiz do projeto e continue de onde parou."*
>
> **Última atualização:** 2026-11-14 13:19 (-03:00)

---

## 1. Contexto do Projeto

- **Nome:** Prumo — *Caixa, Crédito & Patrimônio em Equilíbrio*
- **Repo:** https://github.com/Burnox/prumo (monorepo; branch `main`)
- **Stack:** FastAPI + SQLAlchemy Async + SQLite (backend) · Angular 19 standalone + Signals (frontend) · Docker Compose
- **Containers:** `financa_web` (porta 4200, hot-reload) e `financa_api` (porta 8020)
- **Pastas:** `backend/app/{models,schemas,repositories,services,facades,routers}`, `frontend/src/app`, `data/` (SQLite, ignorado no git)
- **Arquivo front principal:** `frontend/src/app/app.component.ts` (template inline, ~3.2k linhas) + `frontend/src/styles.css`
- **Regra de negócio central:** separar
  - **🏦 Gasto Mensal (Caixa)** = Débito/PIX do mês + **fatura do cartão do mês anterior** (paga neste mês)
  - **💳 Compras no Crédito** = detalhe item a item das compras no cartão feitas no mês selecionado (paga no mês seguinte)

---

## 2. ✅ O que já foi feito

| # | Entrega | Arquivos principais |
|---|---------|---------------------|
| 1 | Menu lateral retrátil (sidebar) com grupos "Acompanhamento do Mês" e "Planejamento & Cadastros", seletor de competência e badges de totais | `app.component.ts`, `styles.css` |
| 2 | Página **Gasto Mensal (Caixa)**: KPIs, linha consolidada da fatura anterior, botão "ver compras do mês anterior", gráfico donut com alternância resumir/expandir fatura | `app.component.ts` |
| 3 | Página **Compras no Crédito**: KPIs (assinaturas, à vista vs parcelado, termômetro vs renda, limite disponível), donut por categoria, filtros (busca, cartão, modalidade, categoria) | `app.component.ts` |
| 4 | Dashboard Geral reescrito para o novo modelo (caixa vs crédito) | `app.component.ts` |
| 5 | Backend: `gerar_relatorio_mensal` agora calcula fatura do mês anterior, total caixa, saldo caixa, categorias separadas (caixa resumido/expandido/crédito) | `services/financeiro_service.py`, `schemas/relatorio.py` |
| 6 | Tipos TS atualizados (`RelatorioMensalResponse`, `FaturaMesAnteriorItem`) | `core/services/financeiro-api.service.ts` |
| 7 | Migração de dados: removida recorrência manual "FATURA AGOSTO" (R$ 2.205,71) e criada compra consolidada no crédito de 08/2026 (descrição contém "(Consolidado)"; é removida automaticamente ao importar o PDF detalhado daquela fatura) | banco SQLite |
| 8 | Fix: salário do contracheque não duplica quando já existe "Salário Recebido" importado no mês | `sincronizar_competencia` |
| 9 | Identidade visual **Prumo**: logo SVG, favicon, paleta (esmeralda `#10B981`, grafite `#0B1120`, safira `#3B82F6`, âmbar `#F59E0B`), fontes Plus Jakarta Sans + JetBrains Mono | `index.html`, `app.component.ts`, `styles.css`, `main.py`, `PALETA_CORES` |
| 10 | `.gitignore` (protege `data/*.db`, csv, pdf), `README.md`, `data/.gitkeep` | raiz |
| 11 | Commit inicial `0e35155`, branch `main`, remote `origin` configurado | git |

---

## 3. 🚧 Em andamento / Pendente

### Ação manual do usuário
- [ ] Rodar `git push -u origin main` (exige autenticação GitHub; se o repo foi criado com README/License, usar rebase ou `--force`)
- [ ] Adicionar a description ao repo no GitHub (opções já sugeridas no chat)

### Mudanças feitas **depois** do commit inicial (verificar `git status`)
- [ ] Criar este `HANDOFF.md` e commitar

### Melhorias sugeridas ainda não implementadas
- [ ] Rever a data de vencimento da fatura (usa `dia_vencimento` do cartão no mês atual; ignora virada de mês se vencimento < fechamento)
- [ ] Quando a regra "último dia do mês → fatura seguinte" muda a competência, validar a exibição nas duas páginas
- [ ] Mensagem de estado vazio/CTA quando a fatura do mês anterior é R$ 0,00 (ex.: "Importe o PDF da fatura")
- [ ] Remover/limpar estilos CSS antigos não usados (`.topbar`, `.nav-tabs`, `.app-shell`)
- [ ] Testes automatizados (backend: `pytest` em `gerar_relatorio_mensal`; frontend: specs dos computed signals)
- [ ] Revisar `docker-compose.yml` para produção (build do Angular + nginx; hoje é dev server)
- [ ] URL da API hard-coded (`http://localhost:8020/api/v1`) em `financeiro-api.service.ts` → mover para environment

---

## 4. ⚠️ Pontos de atenção / Armadilhas conhecidas

1. **Imports de models em scripts avulsos:** ao rodar `docker exec financa_api python -c ...`, importe **todos** os models (`CartaoCredito`, `LancamentoRecorrente`, `Emprestimo`, `Transacao`) antes de consultar, senão o SQLAlchemy falha ao resolver relacionamentos.
2. **Competência x data:** `Transacao.data_competencia` define em qual mês a compra do cartão aparece na página de Crédito; a fatura exibida em "Gasto Mensal" do mês **M** é a soma das compras com cartão do mês **M-1**.
3. **Salário:** recorrência id 14 ("Salário Líquido (Contracheque)"); transações importadas via CSV com "salario" no nome são vinculadas a ela.
4. **Compra "(Consolidado)":** placeholder da fatura de agosto/2026 — apagado automaticamente em `_importar_fatura_pdf` quando houver linhas detalhadas.
5. **Dados reais:** nunca commitar `data/*.db`, CSVs ou PDFs de extrato/fatura.
6. **Hot reload:** front reflete alterações automaticamente; backend pode exigir `docker restart financa_api` após mudanças em modelos.

---

## 5. Comandos úteis

```bash
docker ps -a                                   # status dos containers
docker compose up -d --build                   # subir tudo
docker logs --tail 50 financa_web              # build do Angular
docker logs --tail 50 financa_api              # logs da API
curl -s "http://localhost:8020/api/v1/relatorios/mensal?mes=10&ano=2026" | python3 -m json.tool
git status -s && git log --oneline
```

---

## 6. Template para registrar a próxima tarefa

```markdown
### Tarefa: <título>
- **Objetivo:** <o que deve ser entregue>
- **Status:** Planejada | Em andamento | Bloqueada | Concluída
- **Feito até agora:** <lista + arquivos alterados>
- **Falta fazer:** <checklist>
- **Decisões tomadas:** <e por quê>
- **Como validar:** <comandos / telas / endpoints>
```

### Tarefa ativa atual — Migração PostgreSQL + contas de usuário
- **Plano completo:** `docs/plano_postgres_usuarios.md` (cópia do artefato)
- **Branch:** `feat/postgres-usuarios`
- **Feito:** Fase 0 (backup) e Fase 1 (Postgres + Alembic + cópia dos dados do SQLite, relatórios conferidos).
- **Próximo:** Fase 2 (schema multiusuário: `usuarios`, `perfis`, `rendas`, `planos`, `assinaturas`, `usuario_id` em tudo, remoção do contracheque) seguida das Fases 3–4 (auth + repositórios com escopo).
- **Rodar:** copie `.env.example` → `.env`; `docker compose up -d --build` (a API roda `alembic upgrade head` ao iniciar). Postgres em `127.0.0.1:5432`.
- **Atenção:** `seed_dados_iniciais` ainda cria dados pessoais em banco vazio (removido na Fase 4). A cópia do SQLite usa `TRUNCATE`, então rode-a só quando quiser sobrescrever.
- **Anomalia de dados conhecida:** transação 265 (Salário Recebido set/2026) valia R$ 6.247,16 e foi sobrescrita para R$ 6.468,66 pela propagação do recorrente 14. Restaurar manualmente se quiser o valor real.

### (Histórico) Tarefa anterior
- **Objetivo:** subir o projeto ao GitHub e manter handoff atualizado.
- **Status:** Em andamento (aguardando `git push` do usuário).
- **Feito até agora:** repo local com commit inicial, remote configurado, `HANDOFF.md` criado.
- **Falta fazer:** push, description do repo, commit do `HANDOFF.md`.
