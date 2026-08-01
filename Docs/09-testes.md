# 09 — Estratégia de Testes

> **Mudança de motor (2026-07-31, mesma sessão):** com Postgres + RLS (doc 03 §3.3) desde o MVP, o teste de isolamento por `client_id` deixa de ser **a única garantia** (como seria no plano MySQL) e passa a ser **defesa em profundidade**: o banco já recusa vazar linha entre clientes por definição de política RLS; o teste cobre a classe de erro que RLS não cobre sozinha — sessão/pool mal gerenciado (`SET LOCAL app.client_id` vazando entre requisições reaproveitando conexão, doc 03 §3.3) e a lógica de agregação de `get_benchmarks_agg` (que roda como `SECURITY DEFINER`, portanto **fora** da RLS por desenho — precisa de teste próprio, não herda a proteção automática).

> **Consolidação (auditoria de prontidão, 2026-07-31):** §9.3 ganha uma nota confirmando que a estrutura de teste de regressão já comporta crescimento do checklist para dezenas de checks sem redesenho (complementa `08-roadmap.md`, seção final "Evolução do checklist após o MVP").

## 9.1 Testes unitários (`tests/unit/`, rodam sempre, sem rede)

| Alvo | Casos essenciais |
|---|---|
| `meta/normalize.py` | Payloads reais anonimizados (fixtures) → linhas corretas; centavos→moeda; `actions` → coluna `conversions` conforme `primary_event`; campos ausentes não quebram |
| `analysis/anomalies.py` | Séries sintéticas com anomalia conhecida → flag dispara no dia certo; gates de volume suprimem flag; janelas 7d/14d excluem o período comparado; série < `min_days_series` → sem flag |
| `analysis/reconcile.py` | Junção por campanha (nome e id), fallback agregado, ratios e faixas TRK-01, fusos divergentes |
| **Guard-rails (críticos)** | `MetaReadOnlyClient.request("POST",…)` → `WriteAttemptBlocked`; idem `PUT/DELETE`; idem `params={"method":"post"}`; endpoint `batch` recusado; boot com token contendo `ads_management` (mock de `/me/permissions`) → servidor recusa iniciar |
| Ferramentas C1–C5 | Validação pydantic: `evidence` incompleto rejeitado; `hypothesis` vazia rejeitada; `priority_score` calculado pela ferramenta (ignora valor vindo do modelo); learning `scope=cliente` sem `client_id` rejeitado |
| Banco | Trigger append-only de `decisions` (`RAISE EXCEPTION`, doc 03) + `REVOKE UPDATE/DELETE` no role `sentinela_mcp`; UNIQUE de `metrics_daily` (upsert); CHECKs; `SCOPE_VIOLATION` ao consultar cliente ≠ ativo |
| **RLS — políticas por tabela (novo, primário) [NOVO]** | Conectando como `sentinela_mcp` com `SET LOCAL app.client_id` do cliente A, consultar dados do cliente B diretamente (sem passar pela ferramenta MCP, direto via SQL) e assert que **zero linhas** retornam — testa a política RLS em si (doc 03 §3.3), não a camada de aplicação por cima dela; repetir para cada tabela com `client_isolation` habilitada; teste específico de `learnings` (linhas `scope='geral'` devem aparecer para qualquer `client_id` ativo); teste específico de `get_benchmarks_agg` (roda como `SECURITY DEFINER`, portanto fora da RLS por desenho) garantindo que, abaixo do piso `n` ou violando a regra de dominância (doc 02 C7), a função recusa e nunca "quase" identifica uma conta isolada |
| **Isolamento por `client_id` na aplicação (defesa em profundidade, não mais a única garantia)** | Para **toda** query nomeada em `queries.py` que aceita `client_id`: seed de 2+ clientes com dados sobrepostos e assert de que a consulta do cliente A nunca retorna linha do cliente B — cobre a classe de erro que RLS não cobre sozinha (sessão/pool vazando `app.client_id` entre requisições, doc 03 §3.3); teste de regressão: toda nova query nomeada em `queries.py` que toca tabela com `client_id` precisa vir acompanhada de um teste de isolamento no mesmo PR (regra de revisão, não só de CI) |
| **Dashboard sem rotas de escrita [NOVO]** | Teste que varre `src/dashboard/routers/` (introspecção do app FastAPI, `app.routes`) e falha se existir qualquer rota registrada com método `POST`/`PUT`/`PATCH`/`DELETE`; teste que o role de conexão do dashboard (`sentinela_dashboard`) não tem `INSERT`/`UPDATE`/`DELETE` concedido em nenhuma tabela (consulta a `information_schema.role_table_grants`) — garantia de banco, além da de código; teste que o processo do dashboard falha ao subir se `.env` não tiver `DATABASE_URL_DASHBOARD` mas não falha por ausência de `META_SYSTEM_USER_TOKEN`/`GOOGLE_APPLICATION_CREDENTIALS` |

## 9.2 Testes de integração (`tests/integration/`, marcados `@live`, rodam sob demanda)

- Contra a **Graph API real em conta própria** (não existe sandbox completa de dados de insights; o Graph API Explorer serve para exploração manual de fields, e contas de teste da Meta não têm histórico de veiculação — **[FATO]** por isso a integração usa uma conta real de baixo movimento do próprio BM).
- Casos: paginação real (>1 página de anúncios); headers de rate limit lidos e logados; erro de token inválido → envelope de erro estruturado; `snapshot_account` completo em conta pequena < 2 min; GA4 `runReport` real na propriedade de teste.
- Higiene: `@live` nunca roda em CI automático; requer `RUN_LIVE=1`; qualquer fixture gravada a partir de resposta real passa por script de anonimização (ids trocados, nomes genéricos) antes de entrar no repositório.

## 9.3 Testes de regressão do checklist (`tests/unit/test_checklist_regression.py`)

Propósito: mudanças no YAML ou em `anomalies.py` não podem alterar silenciosamente diagnósticos passados.
Mecânica: fixtures congeladas das 3 contas de validação (semana 5, anonimizadas) + arquivo `expected_flags_v1.json` com as flags esperadas por `check_id`. O teste roda o checklist inteiro sobre as fixtures e compara. Alterou threshold? O teste falha **de propósito** → o PR precisa atualizar o `expected` junto com a justificativa no changelog do YAML — tornando cada recalibração consciente e revisada. Novo check → nova entrada no expected. Este teste é o contrato de versionamento do conhecimento (camada 2 da memória do planejamento).

**[RECOMENDAÇÃO]** Esta estrutura (fixtures + `expected` indexado por `check_id`) já comporta crescimento do checklist de ~20 para dezenas de checks sem mudança de desenho — cada check novo é só mais uma entrada no `expected`, testada isoladamente. Ver `08-roadmap.md`, seção final, para o registro de que esse crescimento é trabalho contínuo esperado pós-MVP, não uma revisão de arquitetura de teste.

## 9.4 Verificações de segurança contínuas
`scripts/smoke_readonly.py` (rodável a qualquer momento): tenta as 4 variantes de escrita contra o client e imprime PASS/FAIL; consulta `tool_logs` por status ≠ ok; confere permissões do token; **[NOVO]** confere que `META_API_VERSION` ainda responde (doc 02 §2.0, procedimento de versão) e alerta se a Meta retornar erro de versão deprecada. Rodar ao fim de cada semana do roadmap e antes de qualquer demo.
