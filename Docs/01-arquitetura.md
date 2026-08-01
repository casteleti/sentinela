# 01 — Arquitetura Técnica Detalhada

> Pacote de especificação técnica do **Agente de Auditoria, Diagnóstico e Recomendação — Meta Ads (MVP, Níveis 1–3)**, com o planejamento estendido até a versão madura (ver `00-visao-geral.md`).
> Documento-fonte estratégico: `planejamento-agente-meta-ads.md`. Nenhuma decisão daquele documento é alterada aqui.
> Convenção herdada: **[FATO]**, **[INFERÊNCIA]**, **[HIPÓTESE — validar na prática]**, **[RECOMENDAÇÃO]**.

> **Consolidação (auditoria de prontidão, 2026-07-31):** `CLAUDE.md` (§1.3) ganha uma regra explícita de processo — teste de isolamento por `client_id` obrigatório no mesmo PR de qualquer query nova — para que a garantia hoje só descrita no doc 09 também apareça onde o comportamento do agente/revisão de código é de fato lido.

> **Mudanças em relação à versão anterior (revisão de planejamento completo, 2026-07-31):**
> 1. Banco trocado de SQLite para **PostgreSQL 18 local** (Laragon), com RLS habilitado desde o dia 1 — ver `03-schema-banco.md` (revisado 2026-07-31 para trocar de MySQL para Postgres; ver `00-visao-geral.md` §0.6, ADR-3).
> 2. Adicionado o **dashboard read-only** (FastAPI + HTMX/Jinja2), rodando como segundo processo local que **lê** o mesmo Postgres (role `sentinela_dashboard`, só `SELECT`, `BYPASSRLS` — doc 03 §3.3) e reutiliza `db/queries.py` — nunca escreve. Especificação completa em `11-dashboard.md`. Gestão (aprovar/rejeitar/executar) continua exclusivamente via chat com o Claude — decisão registrada em `00-visao-geral.md`, ADR-1.
> 3. Estrutura de pastas ganha `src/dashboard/`.
> Nenhuma decisão sobre os guard-rails de somente-leitura na Meta (seção 1.5 abaixo) muda.

---

## 1.1 Diagrama textual da arquitetura

```
┌─────────────────────────── AMBIENTE DO OPERADOR (máquina local) ───────────────────────────────────┐
│                                                                                                      │
│  Operador humano                                                                                    │
│     │  (1) pede auditoria · (10) aprova/rejeita via CHAT · (12) executa mudanças no Gerenciador     │
│     │  (also) abre o dashboard no navegador para CONSULTAR histórico (somente leitura)              │
│     ▼                                                                                                │
│  Claude Code / Claude Desktop  ◄── lê ──  Repositório git                                            │
│  (interface + raciocínio da sessão;        ├─ CLAUDE.md (comportamento persistente)                  │
│   ÚNICA interface de gestão/decisão)        ├─ prompts/ e checklists/ (versionados)                   │
│     │                                       └─ código-fonte                                          │
│     │ tool calls (JSON-RPC via stdio)                                                                │
│     ▼                                                                                                 │
│  Servidor MCP próprio (processo local, stdio)                                                        │
│  ├─ Camada de ferramentas (somente leitura Meta + escrita APENAS no banco local)                     │
│  ├─ Camada de log (toda chamada → tabela tool_logs)                                                  │
│  └─ Guard-rail HTTP: cliente que SÓ emite GET para graph.facebook.com (ver doc 07)                   │
│     │                          │                                    ▲                                │
│     │ GET https                │ SQL (leitura E escrita)            │ SQL (SOMENTE leitura)          │
│     ▼                          ▼                                    │                                │
│  [EXTERNO] Meta Marketing   PostgreSQL 18 local (Laragon), RLS  ──futuro──► Supabase (mesmo Postgres)│
│  Graph API (ads_read)      root sem senha · 127.0.0.1               (doc 03 §3.4)                    │
│     ▲                          ▲    ▲                                                                │
│     │ token System User        │    └──────────────── Dashboard FastAPI + HTMX/Jinja2 (doc 11)       │
│  Secrets (.env / secret manager)│     processo local independente · http://localhost:8000            │
│  — token NUNCA entra no          │     reusa src/db/queries.py · NENHUMA rota de escrita              │
│    contexto do modelo            │                                                                    │
│                                   │                                                                    │
│  [EXTERNO] GA4 Data API (leitura, service account) ◄── módulo tracking                                │
└────────────────────────────────────────────────────────────────────────────────────────────────────┘

Fluxo de dados de uma auditoria (mapeado às 14 etapas do planejamento, seção 15, e ao doc 06):
operador → Claude → MCP.snapshot_account → coletor → Graph API → normalizador → Postgres
        → Claude percorre checklist (04) → MCP.save_diagnosis / save_recommendation → Postgres
        → relatório .md em ./reports/ → operador decide (NO CHAT) → MCP.log_decision → Postgres
        → operador executa manualmente no Gerenciador de Anúncios (fora do sistema)
        → a qualquer momento, o operador também pode abrir o dashboard para CONSULTAR
          o que já está no banco — o dashboard nunca inicia nem participa deste fluxo de decisão.
```

Propriedades de segurança estruturais (não comportamentais):
1. Não existe ferramenta de escrita na Meta no servidor MCP do MVP.
2. O cliente HTTP do coletor rejeita qualquer método ≠ GET (doc 07, guard-rail G1).
3. O token vive em variável de ambiente lida pelo processo MCP; nunca é retornado por ferramenta.
4. Toda chamada de ferramenta é logada antes de executar (`tool_logs`).
5. **[NOVO]** O processo do dashboard não tem acesso a nenhum segredo (`.env` de Meta/GA4) — ele só abre uma conexão de leitura ao Postgres, com o role `sentinela_dashboard` (só `SELECT` concedido em banco, doc 03 §3.3 — garantia dupla: banco + código). Não existe rota HTTP de escrita no dashboard; isso é validado por teste (doc 09, novo item "dashboard sem rotas de mutação").

---

## 1.2 Estrutura de pastas do repositório

```
meta-ads-agent/
├── CLAUDE.md                     # comportamento persistente do agente (conteúdo em 1.3)
├── README.md                     # setup humano: criar app Meta, token, .env, Postgres local, migrar banco
├── .env.example                  # nomes das variáveis, sem valores (doc 07)
├── .gitignore                    # .env, data/, reports/, __pycache__/
├── pyproject.toml                # Python ≥3.11; deps: mcp, httpx, pydantic, google-analytics-data,
│                                  #   sqlalchemy (core, sem ORM pesado) + psycopg (Postgres), fastapi, uvicorn, jinja2
│
├── docs/                         # ESTE pacote (00..17) — referência do Claude Code
│
├── src/
│   ├── mcp_server/
│   │   ├── server.py             # entrypoint MCP (stdio); registra ferramentas
│   │   ├── tools_read.py         # ferramentas de leitura Meta (doc 02, grupo A/B)
│   │   ├── tools_registry.py     # ferramentas de registro no banco (doc 02, grupo C)
│   │   ├── tools_ga4.py          # ferramentas GA4 (doc 05)
│   │   └── logging_mw.py         # middleware: loga toda chamada em tool_logs
│   ├── meta/
│   │   ├── client.py             # cliente Graph API GET-only + paginação + rate-limit backoff
│   │   ├── endpoints.py          # constantes: versão da API, paths, fields por entidade
│   │   └── normalize.py          # payloads Graph → linhas das tabelas snapshot/metrics
│   ├── ga4/
│   │   └── client.py             # GA4 Data API runReport (service account)
│   ├── db/
│   │   ├── connection.py         # Postgres local hoje (psycopg/SQLAlchemy Core); mesma DSN, host trocado no futuro (Supabase)
│   │   ├── migrations/
│   │   │   ├── 001_init.sql      # doc 03 §3.2 (PostgreSQL, com RLS)
│   │   │   └── 002_ga4.sql       # doc 03 §3.2b
│   │   └── queries.py            # consultas nomeadas — ÚNICO ponto de acesso a dados,
│   │                              #   usado pelo MCP E pelo dashboard (nunca SQL solto em nenhum dos dois)
│   ├── analysis/
│   │   ├── anomalies.py          # cálculo de médias móveis e flags do checklist (doc 04)
│   │   └── reconcile.py          # cruzamento Meta × GA4 (doc 05)
│   └── dashboard/                # NOVO — doc 11
│       ├── app.py                # entrypoint FastAPI (uvicorn), monta rotas + templates
│       ├── routers/               # uma rota por visão (clientes, auditorias, diagnósticos, decisões…)
│       └── templates/             # Jinja2 + HTMX; sem build step, sem Node
│
├── prompts/
│   ├── auditoria.md              # roteiro-mestre da auditoria (segue docs 04 e 06)
│   ├── relatorio_template.md     # estrutura do relatório final (doc 06.3)
│   └── copywriting.md            # geração de copies em rascunho (Nível 4 texto)
│
├── checklists/
│   └── auditoria_v1.yaml         # doc 04 — versionado; mudanças via PR
│
├── tests/
│   ├── unit/                     # normalize, anomalies, reconcile, guard-rails, isolamento client_id
│   ├── integration/              # Graph API real em conta própria (marcados @live)
│   └── fixtures/                 # payloads reais anonimizados da Graph API
│
├── scripts/
│   ├── migrate.py                # aplica migrations
│   ├── seed.py                   # cadastro interativo de clients/ad_accounts (contrato em doc 07 §7.2b)
│   ├── snapshot_daily.py         # coleta manual/cron (Fase 2) — chama o mesmo coletor
│   └── smoke_readonly.py         # prova que o cliente HTTP recusa POST (doc 09)
│
├── data/                         # (histórico do SQLite; mantido apenas se necessário para migração de dados antigos)
└── reports/                      # relatórios gerados (gitignored)
```

**[RECOMENDAÇÃO — inalterada]** Linguagem: Python 3.11+ — o SDK MCP oficial em Python é maduro, `httpx` facilita o guard-rail GET-only, o cliente GA4 oficial é Python-first, e agora também: FastAPI/uvicorn/Jinja2 permitem que o dashboard seja escrito na mesma linguagem e reutilize `queries.py` sem duplicar lógica de acesso a dados em uma segunda stack (ex.: PHP/Laravel, que foi cogitado e descartado — ver ADR-2 em `00-visao-geral.md`).

---

## 1.3 Conteúdo recomendado do `CLAUDE.md`

Copiar o bloco abaixo como conteúdo inicial do arquivo `CLAUDE.md` na raiz:

```markdown
# CLAUDE.md — Agente de Auditoria Meta Ads (MVP)

## O que este projeto é
Agente de auditoria, diagnóstico e recomendação para contas Meta Ads.
Autonomia: Níveis 1–3 (leitura, diagnóstico, recomendação) + Nível 4 SOMENTE como
texto/JSON (copies e rascunhos de estrutura). NUNCA escrita na conta Meta nesta fase.
Existe um dashboard local (somente leitura) para consulta — ele NÃO participa do
fluxo de decisão; aprovar/rejeitar/executar continua sendo só no chat com você.

## Regras invioláveis (não negociáveis nesta fase)
1. NUNCA criar, propor criar, ou tentar chamar qualquer operação de escrita na
   Meta Marketing API. Se o usuário pedir, explicar que pertence às Fases 3–5 do
   roadmap (docs 13-15) e oferecer a alternativa: preparar a mudança como texto
   para execução manual no Gerenciador de Anúncios.
2. NUNCA imprimir, logar ou pedir tokens/credenciais. Segredos vivem em .env e
   são lidos apenas por src/meta/client.py e src/ga4/client.py.
3. Toda afirmação de diagnóstico DEVE citar evidência numérica (métrica, período,
   valor, referência de comparação) vinda de ferramenta MCP ou do banco — nunca
   de memória.
4. Aprendizados têm epistemic_status. Nunca tratar `hipotese` como fato; ao usar
   um aprendizado, citar seu status e escopo (cliente/geral).
5. Antes de recomendar algo já rejeitado para o mesmo cliente, consultar
   query_history(tipo="decisions") e mencionar a rejeição anterior e o motivo.
6. Dados de um cliente nunca aparecem em análise de outro; benchmarks só via
   ferramenta de agregados com o mínimo de clientes definido em doc 02 (C7).

## Fluxo padrão de auditoria
Seguir prompts/auditoria.md, que executa checklists/auditoria_v1.yaml item a item,
na ordem: coleta (snapshot_account) → tracking → estrutura → orçamento →
criativos → públicos → síntese → recomendações priorizadas → relatório
(prompts/relatorio_template.md) → registro (save_diagnosis, save_recommendation)
→ decisões humanas (log_decision).

## Convenções de código
- Python 3.11, type hints obrigatórios, pydantic para schemas de ferramenta.
- Toda ferramenta MCP: docstring com contrato de entrada/saída; erros retornam
  {"error": {...}} estruturado, nunca stacktrace cru.
- Migrations: apenas aditivas; nunca editar migration aplicada.
- Testes: mudanças em analysis/ ou checklists/ exigem atualizar tests/ de regressão.
- O dashboard (src/dashboard/) só pode importar de src/db/queries.py para ler dados.
  Nenhuma rota do dashboard pode chamar INSERT/UPDATE/DELETE, direta ou indiretamente.
- Toda query nova em src/db/queries.py que toca uma tabela com coluna client_id exige
  um teste de isolamento por client_id no MESMO PR (doc 09) — o Postgres já impõe RLS
  nativamente (ADR-3, doc 00, doc 03 §3.3), mas o teste continua obrigatório como defesa
  em profundidade (cobre erro de sessão/pool, não só erro de query — doc 03 §3.3).
  PR sem esse teste não deve ser aprovado, mesmo que o resto da mudança esteja correto.

## O que consultar antes de codar
docs/00 (visão geral e roadmap completo), docs/02 (ferramentas), docs/03 (schema),
docs/04 (regras de negócio), docs/07 (segurança — ler ANTES de tocar em
src/meta/client.py), docs/11 (dashboard, antes de tocar em src/dashboard/).
```

---

## 1.4 Onde vive cada peça (resumo de deploy do MVP)

| Peça | Onde roda | Quando roda |
|---|---|---|
| Claude Code/Desktop | Máquina do operador | Sob demanda (sessão) |
| Servidor MCP | Processo filho local (stdio), iniciado pelo cliente Claude | Durante a sessão |
| Coletor/normalizador | Dentro do processo MCP (chamado por ferramenta) ou `scripts/snapshot_daily.py` | Sob demanda; cron só na Fase 2 |
| PostgreSQL 18 | Serviço local do Laragon (`127.0.0.1`) | Sempre disponível enquanto o serviço Postgres estiver ligado |
| **Dashboard (NOVO)** | Processo `uvicorn` local, porta própria (ex.: 8000) | Sob demanda, iniciado manualmente pelo operador quando quiser consultar |
| Segredos | `.env` local (600) | Lidos no boot do MCP; o dashboard não os lê |

Nada roda hospedado no MVP — coerente com a decisão da seção 16 do planejamento e com a ADR-3/ADR-1 registradas em `00-visao-geral.md`.

---

## 1.5 O que NÃO muda com esta revisão (reafirmação)

Esta revisão amplia o horizonte de planejamento (docs 11-17) e troca a peça de banco/adiciona o dashboard, mas **não** antecipa nenhuma capacidade de escrita na Meta para o MVP. As fases 3-5 (escrita assistida/controlada/automatizada) são planejadas em detalhe nos docs 13-15 exatamente para que, quando chegar a hora, a arquitetura já tenha sido pensada — mas nada disso é implementado agora. O guard-rail G1-G5 do doc 07 continua sendo a barreira ativa do MVP.
