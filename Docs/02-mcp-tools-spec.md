# 02 — Especificação do Servidor MCP Próprio

> **Mudanças em relação à versão anterior (revisão de planejamento completo, 2026-07-31):**
> 1. `2.0`: fixação da versão da Graph API deixa de ser só uma recomendação solta e ganha um **procedimento verificável** (script de boot), porque nenhum modelo/documento consegue afirmar com segurança, sem consultar a fonte em tempo real, qual é a versão estável exata na data em que o desenvolvimento realmente começar.
> 2. `C7 get_benchmarks`: adicionado o critério mínimo de agregação (n de clientes/contas) para evitar reidentificação — antes o documento dizia apenas "agregados, sem identificar contas", sem definir o piso numérico.
> Nenhuma outra ferramenta muda de contrato.
> **Consolidação (auditoria de prontidão, 2026-07-31):** todo placeholder `{V}`/`vXX.0` foi eliminado — a versão da Graph API foi verificada via busca (changelog oficial da Meta) e fixada em **v25.0**, com o procedimento de reverificação (abaixo) mantido para o dia 1 real do desenvolvimento, já que a versão pode ter mudado entre a escrita deste documento e o início do código. `C7` ganha nomeação explícita da técnica de controle de disclosure (supressão de célula pequena + regra de dominância).

## 2.0 Convenções globais

- **Versão da Graph API — v25.0, fixada e verificada [FATO — verificado por busca em 2026-07-31, fonte: `developers.facebook.com/docs/graph-api/changelog` e cobertura de imprensa especializada].** Graph API/Marketing API v25.0 foi lançada em 18/02/2026; v23.0 expirou em 09/06/2026 (v24.0 é hoje a versão suportada mais antiga); v26.0 é esperada por volta de setembro/2026 e ainda não foi lançada na data desta revisão. `META_API_VERSION=v25.0` é o valor de partida em `src/meta/endpoints.py`/`.env` (constante única, nunca hardcoded em múltiplos lugares).
  **[FATO]** A Meta versiona a Graph API em ciclo de lançamento de ~3 versões/ano, cada uma suportada por ~2 anos antes de expirar — por isso o valor acima **tem prazo de validade** e o procedimento abaixo continua obrigatório, não é substituído pela verificação feita agora:
  1. No dia 1 real do desenvolvimento, reconfirmar em `developers.facebook.com/docs/graph-api/changelog` se v25.0 ainda é a versão estável recomendada (pode já ter sido sucedida por v26.0, conforme a janela de lançamento acima).
  2. Definir `META_API_VERSION` em `.env` (não hardcoded no código — permite trocar sem rebuild).
  3. `scripts/smoke_readonly.py` (doc 09) ganha um check adicional: na inicialização, chama `GET /v25.0/me?fields=id` e falha alto e claro se a versão configurada responder 400 com erro de versão deprecada — assim uma versão vencida é descoberta no smoke test, não em produção meses depois.
  4. Recalendarizar essa checagem de versão como item do "smoke test semanal" já previsto no risco #1 do doc 10.
- **Base URL:** `https://graph.facebook.com/v25.0` (via `META_API_VERSION`).
- **Autenticação:** `access_token` (System User, escopo `ads_read`) anexado pelo cliente HTTP — nunca aparece nos parâmetros das ferramentas nem nos retornos.
- **Paginação [FATO]:** respostas de listagem trazem `paging.cursors.after`; o cliente segue `after` até esgotar ou até `limit_total`. Ferramentas expõem `limit` simples; a paginação é interna.
- **Rate limits [FATO]:** a Marketing API devolve o header `x-business-use-case-usage` (percentuais de uso por conta) e, em `/insights`, `x-fb-ads-insights-throttle`. O cliente: (a) loga esses headers; (b) se uso > 80%, aplica backoff exponencial; (c) se receber erro código 17/613 (limite), espera e re-tenta 2×, depois retorna erro estruturado. Cota de desenvolvimento é baixa (planejamento, seção 7.1): coletar 1×/dia por conta e cachear.
- **Formato de retorno de TODAS as ferramentas:** JSON com envelope:
  ```json
  { "ok": true, "data": ..., "meta": {"fetched_at": "...", "source": "meta|db|ga4", "api_version": "v25.0"} }
  { "ok": false, "error": {"code": "...", "message": "...", "retryable": true} }
  ```
- **Logging:** o middleware grava em `tool_logs` (doc 03) *antes* da execução: ferramenta, parâmetros (com redação de campos sensíveis), `client_id` da sessão, timestamp; e *depois*: status, duração, contagem de itens.
- **Escopo de sessão:** a sessão MCP carrega um `client_id` ativo (definido por `set_active_client`, que executa `SET LOCAL app.client_id` na conexão Postgres, doc 03 §3.3). Ferramentas que aceitam `client_id` validam que ele == ativo; caso contrário, erro `SCOPE_VIOLATION` — essa validação na aplicação é redundante de propósito: o RLS do Postgres (doc 03 §3.3) já impede a consulta de retornar linha de outro cliente mesmo se essa checagem falhasse, mas o erro explícito é melhor UX/depuração do que uma lista vazia silenciosa.

---

## Grupo A — Leitura de estrutura (Meta)

### A0. `set_active_client`
Define o cliente da sessão. Entrada: `client_slug: str`. Retorno: `{client_id, name, ad_account_ids}`. Fonte: banco (`clients`, `ad_accounts`).

### A1. `list_clients`
Sem entrada. Retorna clientes cadastrados e suas contas. Fonte: banco. Desde a
migration 003 (doc 16 §16.5), cada cliente também traz `metrica_primaria`,
`metrica_secundaria_restricao`, `meta_valor_alvo`, `meta_limite_toleravel`,
`meta_prazo_dias`, `margem_liquida_pct` e `modo_volume` — todos opcionais
(`NULL` até o operador informar); `analysis/economics.py` usa
`margem_liquida_pct` para calcular break-even de ROAS e declara
explicitamente quando não é calculável, nunca silencia a ausência.

### A2. `get_account_overview`
| Entrada | Tipo | Obrig. | Descrição |
|---|---|---|---|
| `ad_account_id` | str (`act_<id>`) | sim | Conta |
**Endpoint [FATO]:** `GET /v25.0/{ad_account_id}?fields=name,account_status,currency,timezone_name,spend_cap,amount_spent,min_daily_budget,business`
**Retorno:** os campos acima + `disable_reason` quando `account_status != 1`.

### A3. `get_campaigns`
| Entrada | Tipo | Obrig. | Default |
|---|---|---|---|
| `ad_account_id` | str | sim | — |
| `status_filter` | list[str] em {ACTIVE, PAUSED, ARCHIVED} | não | ["ACTIVE","PAUSED"] |
| `limit` | int ≤ 500 | não | 200 |
**Endpoint:** `GET /v25.0/{ad_account_id}/campaigns`
`fields=id,name,objective,status,effective_status,buying_type,daily_budget,lifetime_budget,bid_strategy,special_ad_categories,start_time,stop_time,created_time,updated_time`
`filtering=[{"field":"effective_status","operator":"IN","value":[...]}]`
**Retorno:** lista normalizada; orçamentos convertidos de centavos para unidade monetária (a Graph API retorna valores monetários em centavos da moeda da conta — **[FATO]** documentado no recurso AdCampaign).

### A4. `get_adsets`
Entrada: `ad_account_id` (ou `campaign_id`), `status_filter`, `limit`.
**Endpoint:** `GET /v25.0/{ad_account_id}/adsets` (ou `/{campaign_id}/adsets`)
`fields=id,name,campaign_id,status,effective_status,daily_budget,lifetime_budget,bid_strategy,bid_amount,billing_event,optimization_goal,targeting,promoted_object,attribution_spec,start_time,end_time,learning_stage_info`
**Notas:** `targeting` retorna objeto grande — o normalizador extrai resumo (geos, idades, gêneros, custom_audiences ids/nomes, `targeting_automation.advantage_audience`); `learning_stage_info.status` alimenta o check de aprendizagem (doc 04).

### A5. `get_ads`
Entrada: `ad_account_id` | `adset_id`, `status_filter`, `limit`.
**Endpoint:** `GET /v25.0/{ad_account_id}/ads`
`fields=id,name,adset_id,campaign_id,status,effective_status,creative{id},preview_shareable_link,created_time,updated_time`

### A6. `get_creatives`
Entrada: `ad_account_id` | `creative_ids: list[str]`.
**Endpoint:** `GET /v25.0/{ad_account_id}/adcreatives` ou `GET /v25.0/?ids=<id1,id2>`
`fields=id,name,title,body,object_story_spec,asset_feed_spec,url_tags,link_url,call_to_action_type,thumbnail_url`
**Nota:** `url_tags` e as URLs dentro de `object_story_spec`/`asset_feed_spec` alimentam a auditoria de UTMs (docs 04/05). `asset_feed_spec` cobre anúncios flexíveis/dinâmicos.

### A7. `get_audiences`
Entrada: `ad_account_id`, `limit`.
**Endpoint:** `GET /v25.0/{ad_account_id}/customaudiences`
`fields=id,name,subtype,approximate_count_lower_bound,approximate_count_upper_bound,delivery_status,operation_status,lookalike_spec,retention_days,time_updated`
**Nota [FATO]:** contagens exatas não são expostas; usar os bounds aproximados. Nenhum dado de indivíduo é acessível — e nada disso é persistido além de metadados (planejamento, 12.2).

---

## Grupo B — Insights e métricas (Meta)

### B1. `get_insights`
| Entrada | Tipo | Obrig. | Default |
|---|---|---|---|
| `object_id` | str (conta, campanha, adset ou ad) | sim | — |
| `level` | enum: account, campaign, adset, ad | sim | — |
| `date_preset` | enum Meta (`last_7d`,`last_30d`,`last_90d`, …) OU | não | — |
| `time_range` | {since: "YYYY-MM-DD", until: "YYYY-MM-DD"} | não | últimos 30d |
| `time_increment` | int (1 = diário) ou "all_days" | não | 1 |
| `breakdowns` | list[str] ⊆ {age, gender, publisher_platform, platform_position, device_platform, country} | não | [] |
**Endpoint [FATO]:** `GET /v25.0/{object_id}/insights`
`fields=spend,impressions,reach,frequency,clicks,ctr,cpc,cpm,inline_link_clicks,inline_link_click_ctr,actions,action_values,cost_per_action_type,purchase_roas,date_start,date_stop`
**Notas [FATO]:**
- Conversões vêm no array `actions` (pares `action_type`/`value`, ex.: `purchase`, `lead`, `offsite_conversion.fb_pixel_purchase`); o normalizador mapeia os `action_type` relevantes do cliente (configurados em `clients.primary_event`) para colunas planas.
- Dados recentes sofrem reprocessamento (atribuição); a coleta diária recoleta a janela dos últimos 3 dias e faz upsert (doc 03, chave única por entidade+data).
- `/insights` é o endpoint mais suscetível a throttling — respeitar `x-fb-ads-insights-throttle`; 1 chamada por nível por período, nunca por entidade individual quando `level` resolver.

### B2. `snapshot_account`
Orquestra a coleta completa e persiste (etapas 3–4 do fluxo).
Entrada: `ad_account_id`, `periods: list = ["last_7d","last_30d","last_90d"]`, `daily_days: int = 90`.
Comportamento: chama A2–A7 + B1 (níveis campaign/adset/ad, `time_increment=1` para a série diária) → `normalize.py` → upsert em `entity_snapshots` e `metrics_daily` → retorna resumo `{entities: {...contagens}, days_loaded, warnings[]}`.

### B3. `get_metrics_series` (banco)
Série histórica já normalizada, para o cálculo de anomalias.
Entrada: `entity_type`, `entity_id`, `metric: str`, `days: int = 30`. Fonte: `metrics_daily`. Retorno: `[{date, value}]` + média móvel 7d/14d calculada em `analysis/anomalies.py`.

### B4. `get_structural_changes` (banco — doc 16 §16.12, guardrail GR-14)
Entidades cujo `status`/`effective_status`/`daily_budget`/`lifetime_budget` mudou entre a última e a penúltima coleta (`snapshot_account`) para o cliente ativo. Entrada: `entity_type: Optional[str]`. Fonte: `entity_snapshots` (mesma base de `get_entity_snapshots_with_diff`, já usada pelo dashboard — esta é a primeira vez que o dado fica visível para o agente via MCP, não só na UI). **Não é rollback**: o agente nunca escreve na Meta (`CLAUDE.md` regra 1); é visibilidade do que mudou na conta desde a última coleta, citável como evidência num diagnóstico.

### B5. `get_client_events` (banco — doc 16 §16.11 item 2, GR-19)
Eventos externos anotados (`client_events`, migration 006) para o cliente ativo. Entrada: `since: Optional[date]`, `until: Optional[date]`. Consultar antes de interpretar uma anomalia como problema interno — feriado/mudança de política/promoção de concorrente anotados aqui não devem contaminar a atribuição de causa de um teste ou virar um `check_id` disparado por engano.

---

## Grupo C — Registro (banco; únicas ferramentas de escrita, e só no banco local)

### C1. `save_diagnosis`
| Entrada | Tipo | Obrig. |
|---|---|---|
| `ad_account_id` | str | sim |
| `check_id` | str (id do item no checklist YAML) | sim |
| `severity` | enum: info, atencao, critico | sim |
| `finding` | str (texto do problema) | sim |
| `evidence` | objeto JSON {metric, period, value, baseline, delta_pct} | sim |
| `entity_type` | enum: account, campaign, adset, ad (doc 16 §16.6) | não |
| `entity_id` | str | não |
| `confidence` | enum: alto, medio, baixo (GR-18, doc 16 §16.12) | não |
Retorno: `{diagnosis_id}`. Regra: `evidence` é obrigatório e validado por pydantic — implementa a regra 3 do CLAUDE.md. `entity_type`/`entity_id` alimentam o guardrail de C2; preencher quando o achado é sobre uma entidade específica, não a conta inteira.

### C2. `save_recommendation`
Entrada: `diagnosis_ids: list[int]`, `title`, `rationale`, `hypothesis` (formato "se X, esperamos Y em Z dias"), `impact: 1-5`, `effort: 1-5`, `risk: 1-5`, `priority_score: float` (= impacto × (6−esforço) × (6−risco), calculado pela ferramenta, não pelo modelo), `remeasure_after_days: int`, `confidence: enum{alto,medio,baixo}` opcional (GR-18).
Retorno: `{recommendation_id, status: "proposta"}` + `concurrent_warning` opcional (doc 16 §16.6 item 4, GR-08 "uma variável por vez"): presente quando algum `diagnosis_id` tem entidade preenchida e já existe outra recomendação `proposta` tocando a mesma entidade — nunca bloqueia o salvamento, só sinaliza.

### C3. `log_decision`
Entrada: `recommendation_id`, `decision: enum{aprovada, rejeitada, adiada}`, `decided_by: str`, `reason: str`.
Efeito: insere em `decisions` (append-only) e transiciona o status da recomendação. **[FATO do design]** Não existe update de decisão; mudança de ideia = novo registro.

### C4. `log_execution`
Entrada: `recommendation_id`, `executed_by`, `executed_at`, `notes` (o que foi feito manualmente no Gerenciador). Transiciona status → `executada` e agenda `remeasure_on = executed_at + remeasure_after_days`.

### C5. `save_learning`
Entrada: `scope: enum{cliente, geral}`, `client_id` (obrig. se scope=cliente), `statement`, `epistemic_status: enum{hipotese, testado_1x, validado, refutado, desatualizado}`, `evidence_refs: list[int]` (recommendation_ids), `revalidate_after: date`, `tags: dict[str,str]` opcional (doc 16 §16.7 — vocabulário controlado `angulo`/`formato`/`funnel_stage`, ver `analysis/taxonomy.py`; chave/valor fora do vocabulário retorna erro, não grava tag inválida).

### C6. `query_history`
Entrada: `kind: enum{diagnoses, recommendations, decisions, learnings, executions}`, `client_id`, filtros opcionais (`status`, `since`, `check_id`). Retorno: linhas da respectiva tabela do cliente ativo. É a ferramenta da etapa 7 do fluxo.

### C7. `get_benchmarks`
Entrada: `metric`, `objective`, `period`. Retorno: **apenas agregados** (mediana, p25, p75, n) cross-clientes, sem identificar contas — única visão cross-cliente permitida (planejamento, 12.3).

**Critério mínimo de agregação (resolve lacuna da versão anterior) [HIPÓTESE — validar na prática, valor de partida]:**
- A ferramenta **recusa responder** (retorna `{"ok": false, "error": {"code": "INSUFFICIENT_N", ...}}`) se o grupo `(objective, period, métrica)` tiver `n < 5` contas distintas com dado no período. Com `n` pequeno, mediana/p25/p75 se aproximam demais de expor o valor de uma conta específica — especialmente quando o operador sabe quem são os clientes cadastrados (o próprio operador é, hoje, o único usuário do sistema, mas o piso é definido pensando na escala 10→100 do doc 16, quando o resultado pode circular para clientes ou outros operadores).
- `n` conta **contas de anúncio**, não clientes — um cliente com 3 contas não deve contar como 3 para fins de piso, mas cada conta é um ponto de dado independente na distribuição. **[RECOMENDAÇÃO]** a query de `get_benchmarks` deve, além de filtrar `n < 5`, também **desduplicar por `client_id`** ao contar `n` mínimo (usar `COUNT(DISTINCT client_id)`), justamente para não inflar o piso com um único cliente multi-conta.

**Técnica de controle de disclosure (nomeada explicitamente — resolve pedido de rigor da auditoria de prontidão):** o piso `n≥5` é uma aplicação de **supressão de célula pequena** (small cell suppression), a mesma técnica usada por estatísticas oficiais para evitar identificar um respondente individual num agregado — aqui, `n≥5` é o equivalente a um **k-anonimato com k=5** aplicado ao grupo `(objective, period, metric)`: nenhuma resposta é liberada a menos que pelo menos 5 clientes distintos componham o grupo.

`n≥5` sozinho não é suficiente se a distribuição for muito concentrada — **[RECOMENDAÇÃO — regra de dominância, técnica padrão de controle estatístico de disclosure]** adicionar uma segunda verificação: se **1 único `client_id` representar mais de 50% do `spend` total do grupo no período** (regra de dominância simplificada, tipo "p%-rule"), a ferramenta também recusa com `INSUFFICIENT_N`, mesmo que `n≥5` — porque, nesse caso, a mediana/p25/p75 do grupo se aproxima demais do valor daquele cliente dominante, e `n≥5` sozinho mascararia isso.
```sql
-- pseudocódigo da dupla checagem, executada antes de calcular os percentis
SELECT COUNT(DISTINCT client_id) AS n,
       MAX(spend_total_cliente) / SUM(spend_total_cliente) AS share_maior_cliente
FROM agregado_do_grupo;
-- recusa se n < 5 OU share_maior_cliente > 0.50
```
- Quando o MVP tiver poucos clientes cadastrados (fase inicial, ver doc 16 "1 cliente"), é esperado e aceitável que `get_benchmarks` responda `INSUFFICIENT_N` na maior parte das consultas — isso não é um bug, é o guard-rail funcionando como projetado.
- Estes pisos (`n≥5`, dominância `50%`) são revisados junto com a calibração do checklist (doc 08, Semana 6) e devem subir a régua, não descer, à medida que a base de clientes cresce e a granularidade dos filtros (`objective`, `period`, `metric` combinados) aumenta o risco de grupos pequenos.

### C8. `add_client_event` (doc 16 §16.11 item 2, GR-19)
Entrada: `event_date: date`, `tipo: enum{feriado, mudanca_politica, promocao_concorrente, outro}`, `descricao: str`. Retorno: `{client_event_id}`. Anota evento externo de forma estruturada (tabela `client_events`, migration 006) para o cliente ativo — antes disso, só existia como texto livre em `clients.notes`, não consultável separadamente ao interpretar uma anomalia. Leitura correspondente: `get_client_events` (B5).

---

## 2.1 O que deliberadamente NÃO existe neste servidor
Ferramentas de escrita na Meta (`create_*`, `update_*`, `pause_*`, orçamento, públicos), ferramenta de acesso arbitrário a URL da Graph API, ferramenta que retorne o token, consultas SQL livres (apenas `queries.py` nomeadas). A ausência é o controle.
