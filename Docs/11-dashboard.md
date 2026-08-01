# 11 — Dashboard (somente leitura)

> Documento novo (revisão de planejamento completo, 2026-07-31). Depende das decisões já registradas em `00-visao-geral.md` (ADR-1: gestão só via chat; ADR-2: dashboard em FastAPI+HTMX, não React/PHP; ADR-3: PostgreSQL local com RLS).
> **Mudança de motor (2026-07-31, mesma sessão):** §11.5 reforçada — com Postgres, "somente leitura" passa a ser garantia de banco (role `sentinela_dashboard`, só `SELECT`) além de código.

## 11.1 Objetivo e não-objetivos

**Objetivo:** dar ao operador uma forma de **consultar** — sem abrir uma sessão do Claude Code — o que já está registrado no banco: clientes, contas, snapshots estruturais, métricas, diagnósticos, recomendações, decisões, execuções pendentes e aprendizados. É uma janela para dados que já existem; não processa nada novo.

**Não-objetivos (fora de escopo permanente enquanto a ADR-1 valer):**
- Aprovar, rejeitar ou adiar recomendações.
- Registrar execuções.
- Editar `clients`/`ad_accounts` (isso é `scripts/seed.py`, doc 07 §7.2b, fora do dashboard).
- Disparar uma nova auditoria/coleta (`snapshot_account`) — o dashboard não chama o MCP, não chama a Meta, não chama o GA4.
- Autenticação multiusuário — MVP é single-operator, bind local.

## 11.2 Stack e por que não React/PHP (ver ADR-2 em `00-visao-geral.md`)

- **FastAPI** servindo HTML server-side com **Jinja2** + **HTMX** para as poucas interações dinâmicas (filtros, paginação, troca de aba) sem escrever JavaScript customizado nem exigir build (`npm run build`).
- **Sem Node no caminho crítico:** embora o Laragon tenha Node v22 disponível, o dashboard não depende dele — HTMX é um único arquivo `.js` estático (vendorizado em `src/dashboard/static/htmx.min.js`, sem CDN, para funcionar 100% offline).
- **CSS:** um único arquivo estático simples, sem framework (Tailwind exigiria build). Isso é uma escolha deliberada de manter o dashboard como o menor pedaço de superfície possível — ver risco #14 do doc 10.
- **Mesma linguagem do backend (Python):** motivo central da escolha (doc 01 §1.2) é reaproveitar `src/db/queries.py` sem duplicar a lógica de acesso a dados em outra stack.

## 11.3 Rotas (todas `GET`; nenhuma exceção)

| Rota | Tela | Dado (via `queries.py`) |
|---|---|---|
| `/` | Lista de clientes com status resumido: última auditoria, decisões pendentes, reavaliações pendentes | `list_clients`-equivalente + agregados de `recommendations.status='proposta'` e `executions.outcome IS NULL AND remeasure_on<=hoje` |
| `/clients/{slug}` | Ficha do cliente: contas, `target_cpa`/`target_roas`, `ga4_property_id`, `notes` | `clients` + `ad_accounts` |
| `/clients/{slug}/snapshots` | Última foto estrutural por entidade (campanhas/adsets/ads), com filtro por `entity_type` e diff simples vs. dia anterior | `entity_snapshots` (última `snapshot_date` + comparação) |
| `/clients/{slug}/metrics` | Série de métricas por entidade (tabela + sparkline SVG gerado no servidor, sem lib de gráfico) | `metrics_daily` via `get_metrics_series`-equivalente |
| `/clients/{slug}/audits/{audit_run_id}` | Visão consolidada de uma auditoria: diagnósticos + recomendações + decisões + execuções ligadas ao mesmo `audit_run_id` | `diagnoses`, `recommendations`, `recommendation_diagnoses`, `decisions`, `executions` (join por `audit_run_id`) |
| `/clients/{slug}/diagnoses` | Lista filtrável por `severity`/`check_id`/período | `diagnoses` |
| `/clients/{slug}/recommendations` | Lista filtrável por `status`; destaque visual para `proposta` (pendente de decisão) | `recommendations` |
| `/clients/{slug}/decisions` | Histórico append-only, ordem cronológica | `decisions` |
| `/clients/{slug}/executions` | Execuções e reavaliações — destaque para `remeasure_on <= hoje AND outcome IS NULL` | `executions` |
| `/clients/{slug}/learnings` | Aprendizados do cliente + gerais, com `epistemic_status` visível e cor por status | `learnings` (`scope='cliente' OR scope='geral'`) |
| `/benchmarks` | Agregados cross-cliente (mesmo piso `n≥5` de `get_benchmarks`, doc 02 C7) | Query de agregação, nunca lista contas individuais |
| `/reports` | Lista de arquivos `.md` em `reports/` com link para abrir/baixar | Leitura de diretório, não de banco |
| `/logs` | `tool_logs` filtrável por `status`, útil para depurar sem abrir o banco na mão | `tool_logs` |

**Partials HTMX** (não são "rotas" no sentido de tela, são fragmentos trocados via `hx-get`): `/htmx/clients/{slug}/metrics-table`, `/htmx/clients/{slug}/diagnoses-filtered`, etc. — mesma regra: só `GET`, sempre chamando `queries.py`.

## 11.4 Camada de dados

O dashboard **não tem seu próprio módulo de acesso a dados**. Importa exclusivamente de `src/db/queries.py` — as mesmas funções nomeadas que o servidor MCP usa para `query_history`, `get_metrics_series` etc. Isso não é só economia de código: é a garantia de que **não existem duas fontes de verdade para "como consultar client_id com segurança"** — se `queries.py` aplica o filtro de isolamento corretamente, o dashboard herda essa garantia automaticamente; se `queries.py` tiver um bug de isolamento, o teste obrigatório do doc 09 pega antes de chegar ao dashboard.

Onde uma tela do dashboard precisar de uma consulta que ainda não existe em `queries.py` (ex.: "última auditoria por cliente" para a home), a consulta é **adicionada a `queries.py`**, nunca escrita solta dentro de `src/dashboard/`.

## 11.5 Garantias técnicas (o que "somente leitura" significa em código E em banco, não só em intenção)

**Mudança de motor (2026-07-31):** com Postgres, a garantia de somente-leitura deixa de ser só de código — o dashboard conecta como o role `sentinela_dashboard` (doc 03 §3.3), que **só tem `GRANT SELECT`** no banco. Mesmo que um bug de código tentasse um `INSERT`, o Postgres recusaria antes de qualquer trigger ou lógica de aplicação entrar em ação — duas camadas independentes, não uma.

1. Nenhum import de `src/meta/`, `src/ga4/` ou `src/mcp_server/` dentro de `src/dashboard/` — impossível chamar Meta/GA4 ou disparar coleta a partir do dashboard, mesmo por engano.
2. **Camada de banco (nova, mais forte que a de código sozinha):** o role `sentinela_dashboard` não tem `INSERT`/`UPDATE`/`DELETE` concedido em nenhuma tabela (doc 03 §3.3) — verificável com uma consulta a `information_schema.role_table_grants`, testada em CI (doc 09).
3. **Camada de código (defesa em profundidade sobre a de banco):** nenhuma função de `queries.py` chamada a partir de `src/dashboard/` pode ser uma das que fazem escrita (essas são só chamadas pelas ferramentas MCP C1-C5, com o role `sentinela_mcp`). **[RECOMENDAÇÃO]** nomear as funções de escrita com prefixo `write_` em `queries.py` facilita uma checagem estática simples (grep/lint) de que `src/dashboard/` nunca importa nada com esse prefixo.
4. Teste de suíte (doc 09) introspecciona `app.routes` do FastAPI e falha se houver método diferente de `GET`/`HEAD` em qualquer rota registrada.
5. Bind default `127.0.0.1` (doc 07 §7.1); mudar para `0.0.0.0` exigiria decisão explícita e não é o padrão de nenhum ambiente descrito neste pacote.
6. `sentinela_dashboard` tem `BYPASSRLS` (doc 03 §3.3) — isso é intencional (o operador vê todos os clientes por design), não uma brecha: `BYPASSRLS` só afasta o filtro por `client_id`, não concede nenhum privilégio de escrita, que continua bloqueado pelo item 2.

## 11.6 Critério para reavaliar este escopo no futuro

Este documento — e a ADR-1 que ele implementa — devem ser **reabertos formalmente** (não incrementados silenciosamente) se qualquer uma destas condições surgir:
- Mais de um operador precisando agir sobre o mesmo cliente sem estar na mesma sessão de chat.
- Um cliente da agência pedindo acesso de leitura ao próprio dashboard (isso introduz autenticação e RBAC — pré-requisito natural seria já ter migrado para Postgres/Supabase, doc 03 §3.4, dado que RLS passa a importar de verdade).
- Necessidade de ação a partir do dashboard que hoje só existe via chat (ex.: um botão "aprovar" apareceria como conveniência) — **[RECOMENDAÇÃO]** resistir a essa tentação enquanto o volume de recomendações pendentes for administrável por chat; se isso mudar, é sinal de escala (doc 16), não de preguiça de abrir o Claude Code.

Nenhuma dessas condições está presente hoje; este documento descreve o dashboard como ele deve nascer, não uma versão "provisória" de um app maior.
