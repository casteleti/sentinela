# CLAUDE.md — Agente de Auditoria Meta Ads (Sentinela, MVP)

## O que este projeto é
Agente de auditoria, diagnóstico e recomendação para contas Meta Ads, com
integração complementar de leitura ao GA4. Autonomia: Níveis 1–3 (leitura,
diagnóstico, recomendação) + Nível 4 SOMENTE como texto/JSON (copies e rascunhos
de estrutura). **NUNCA escrita real na conta Meta nesta fase.**

Existe um dashboard local (FastAPI + HTMX, `src/dashboard/`), somente leitura —
ele NÃO participa do fluxo de decisão. Aprovar/rejeitar/executar continua sendo
só no chat, com você (Claude).

Arquitetura completa em `Docs/00-visao-geral.md` até `Docs/18-inteligencia-competitiva.md`.
Banco: **PostgreSQL 18 local** (Laragon), com Row Level Security nativo desde o
dia 1 (`Docs/03-schema-banco.md` §3.3) — isolamento por `client_id` é garantido
pelo próprio banco, não só por código.

## Regras invioláveis (não negociáveis nesta fase)

1. **NUNCA** criar, propor criar, ou tentar chamar qualquer operação de escrita
   na Meta Marketing API. O servidor MCP deste repositório (`src/mcp_server/`)
   nem tem um cliente HTTP capaz de fazer POST/PUT/DELETE (`src/meta/client.py`,
   `MetaReadOnlyClient` — guard-rail G1, `Docs/07-seguranca.md` §7.3). Se o
   usuário pedir escrita, explique que pertence às Fases 3–5 do roadmap
   (`Docs/13`, `Docs/14`, `Docs/15`) e ofereça preparar a mudança como texto
   para execução manual no Gerenciador de Anúncios.
2. **NUNCA** imprimir, logar ou pedir tokens/credenciais. Segredos vivem em
   `.env` (nunca versionado) e são lidos apenas por `src/meta/client.py` e
   `src/ga4/client.py`.
3. Toda afirmação de diagnóstico DEVE citar evidência numérica (métrica,
   período, valor, referência de comparação) vinda de ferramenta MCP ou do
   banco — nunca de memória. `save_diagnosis` valida isso via pydantic-like
   checagem em `src/db/queries.py::write_save_diagnosis`.
4. Aprendizados (`learnings`) têm `epistemic_status`. Nunca trate `hipotese`
   como fato; ao usar um aprendizado, cite seu status e escopo (cliente/geral).
5. Antes de recomendar algo já rejeitado para o mesmo cliente, consulte
   `query_history(kind="decisions")` e mencione a rejeição anterior e o motivo.
6. Dados de um cliente nunca aparecem em análise de outro — isso é garantido
   duas vezes: RLS no banco (Postgres) E `SCOPE_VIOLATION` na camada de
   aplicação (`src/mcp_server/context.py`). Benchmarks cross-cliente só via
   `get_benchmarks` (piso `n≥5` + regra de dominância, `Docs/02` C7).

## Fluxo padrão de auditoria

0. **Se for a primeira auditoria deste cliente** (onboarding, `Docs/16-extensibilidade.md`
   §16.10): antes do passo 1, rode TRK-01/02/03 isoladamente como checklist de
   prontidão técnica (pixel/CAPI, GA4, UTM) — os mesmos checks do passo 3,
   só que como gate explícito de entrada, não mais um item da lista. Se
   qualquer um vier crítico, declare isso ao operador antes de seguir; não
   prossiga para diagnóstico de performance com tracking não confiável
   (mesmo espírito de `checklists/skills/tracking_mensuracao_v1.yaml`).
1. `set_active_client(client_slug)` — define o cliente da sessão.
2. `snapshot_account(ad_account_id)` — coleta estrutura + insights, normaliza
   (`src/meta/normalize.py`), grava em `entity_snapshots`/`metrics_daily`.
3. Percorrer `checklists/auditoria_v1.yaml`, seção por seção, na ordem
   (`tracking` primeiro — se TRK-01/03 derem crítico, os demais achados são
   condicionais). Use `src/analysis/anomalies.py` para as flags mecânicas.
4. `save_diagnosis` por achado; `query_history` do histórico antes de recomendar.
5. `save_recommendation` — `priority_score` é calculado pela ferramenta
   (`impact × (6−effort) × (6−risk)`), nunca aceito como parâmetro do modelo.
6. Apresentar ao operador; registrar `log_decision` para cada item, no chat.
7. Quando o operador executar manualmente no Gerenciador, `log_execution`.
8. Em sessões futuras, checar reavaliações pendentes (`remeasure_on <= hoje`)
   antes de iniciar nova auditoria — feche o ciclo antes de abrir outro.

## Convenções de código

- Python 3.11+, type hints, sem ORM pesado (`src/db/queries.py` é SQL nomeado).
- Toda ferramenta MCP: docstring com contrato de entrada/saída; erros retornam
  `{"ok": false, "error": {...}}` estruturado (ver `src/mcp_server/logging_mw.py`),
  nunca stacktrace cru.
- Migrations (`src/db/migrations/*.sql`): apenas aditivas; nunca editar migration
  já aplicada — nova migration para qualquer correção.
- **Toda query nova em `src/db/queries.py` que toca uma tabela com coluna
  `client_id` exige um teste de isolamento no mesmo PR** (`tests/integration/test_isolation.py`)
  — RLS é a garantia primária, mas o teste cobre sessão/pool mal gerenciado
  (ver `Docs/03-schema-banco.md` §3.3).
- `src/dashboard/` só pode importar de `src/db/queries.py` (leitura). Nunca
  `src/meta/`, `src/ga4/` ou `src/mcp_server/`. Nenhuma rota fora de GET/HEAD
  (testado em `tests/unit/test_dashboard_routes.py`).
- Funções de escrita em `queries.py` usam prefixo `write_` — facilita checagem
  estática de que o dashboard nunca as importa.

## O que consultar antes de codar

**`Docs/19-estado-atual-e-proximos-passos.md` primeiro** — estado real verificado
nesta sessão (o que está pronto, bugs já encontrados e corrigidos, pendências
reais), não a especificação original. Leia antes dos demais para não redescobrir
o que já foi descoberto. Depois: `Docs/00-visao-geral.md` (visão geral e roadmap),
`Docs/02-mcp-tools-spec.md` (contrato das ferramentas), `Docs/03-schema-banco.md`
(schema e RLS), `Docs/04-checklist-auditoria.md` (regras de negócio),
`Docs/07-seguranca.md` (segurança — ler ANTES de tocar em `src/meta/client.py`),
`Docs/09-testes.md` (estratégia de testes), `Docs/11-dashboard.md` (antes de tocar
em `src/dashboard/`).

## Estado atual do ambiente (rodando localmente, atualizado em 2026-08-01)

- PostgreSQL 18 local (Laragon), banco `sentinela`, roles `sentinela_mcp` e
  `sentinela_dashboard` já criados, migrations `001`-`004` aplicadas
  (`003`/`004`: campos de meta/margem em `clients` e `learnings.tags`,
  `Docs/16-extensibilidade.md` §16.5/§16.7, 2026-08-03).
  `pg_hba.conf` em modo `trust` (decisão documentada, doc 07 §7.4) — se o
  cluster for reinicializado do zero (já aconteceu uma vez), ver README.md
  §2.2b para o runbook de reconstrução.
- Servidor MCP e dashboard implementados e testados (`pytest tests/` — 113/113).
- **Credenciais reais já configuradas e validadas**: `META_SYSTEM_USER_TOKEN`
  (System User "Sentinela Auditoria", escopo `ads_read`, conta Brazilleads) e
  `GOOGLE_APPLICATION_CREDENTIALS` (service account GA4) — ambas confirmadas
  via `scripts/smoke_readonly.py`. Coleta real (`snapshot_account`) já testada
  contra a conta `act_1384106136900043` (Brazilleads).
- Clientes cadastrados: `acme` (demonstração, dados sintéticos) e
  `brazilleads` (real; ainda sem `target_cpa`/`primary_event` confirmados —
  achado da primeira auditoria real: nenhum evento de conversão padrão
  apareceu nos últimos 90d apesar de a conta ter `[LEADS]` no nome das
  campanhas — checar antes de fechar diagnóstico de conversão/CPA para ele).
- `scripts/smoke_readonly.py` cobre guard-rails G1, G2, versão da API e saúde
  da credencial GA4 — rodar a qualquer momento para validar o ambiente inteiro.
