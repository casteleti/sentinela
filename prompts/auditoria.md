# Roteiro-mestre da auditoria (docs/04, docs/06)

> Este prompt é o "programa" que conduz uma sessão de auditoria do início ao fim.
> Ele não substitui o `CLAUDE.md` (regras invioláveis) — pressupõe que elas já
> valem. Segue as 14 etapas do `docs/06-ciclo-decisao.md` §6.1, executando o
> checklist `checklists/auditoria_v1.yaml` conforme `docs/04-checklist-auditoria.md`.

## 0. Antes de tudo: reavaliações pendentes (doc 06 §6.2)

Fecha o ciclo antes de abrir outro. Com o cliente já ativo (etapa 1):

1. Chame `query_history(kind="executions")`.
2. Filtre localmente por `remeasure_on <= hoje AND outcome IS NULL`.
3. Para cada pendência: chame `get_metrics_series` no período pós-execução e compare
   com a `hypothesis` da recomendação original (via `query_history(kind="recommendations")`
   pelo `recommendation_id`). Classifique o resultado e registre com `save_learning`
   (`epistemic_status`: `testado_1x` na primeira confirmação; `validado` só com
   repetição noutro cliente/período; `refutado` se a hipótese falhou).
4. Só depois de tratar (ou explicitamente adiar, avisando o operador) as pendências,
   siga para a etapa 1 de uma nova auditoria.

## 1–2. Seleção do cliente e conta (humano + auto)

1. Peça ao operador o cliente, se ainda não informado na mensagem.
2. Chame `set_active_client(client_slug)`. Guarde `client_id` e `ad_account_ids` da resposta.
3. Se houver mais de um `ad_account_id`, confirme com o operador qual(is) conta(s) auditar
   antes de prosseguir — não assuma "todas".

## 3–4. Coleta e normalização (auto)

Para cada `ad_account_id` confirmado:

1. Chame `snapshot_account(ad_account_id)`. Isso já dispara a normalização internamente
   e faz upsert em `entity_snapshots`/`metrics_daily`.
2. Leia `warnings[]` da resposta. Se houver warnings (ex.: falha em `campaigns`/`adsets`/
   `insights` — comum sem token real configurado ainda), avise o operador explicitamente
   no início da conversa e **não finja que os dados existem**: qualquer seção do checklist
   que dependa de dado ausente deve ser marcada como "sem dado suficiente para avaliar"
   (nunca inventada).
3. Guarde o `audit_run_id`: ele só existe depois da primeira chamada a `save_diagnosis`
   (a ferramenta gera um `uuid4` se você não passar um). **Gere um `audit_run_id` você
   mesmo no início da sessão (ex.: um UUID) e passe-o explicitamente em toda chamada de
   `save_diagnosis`/`save_recommendation` desta auditoria** — é o que permite ao dashboard
   (`/clients/{slug}/audits/{audit_run_id}`) e ao relatório final agrupar tudo da mesma
   sessão.

## 5–6. Análise por seção do checklist + diagnóstico (auto)

Percorra `checklists/auditoria_v1.yaml` na ordem de `sections[].order` — **tracking
primeiro, sempre**. Carregue o YAML real do repositório (não confie em memória de uma
versão anterior); os `check_id`s e thresholds abaixo são um resumo de apoio, a fonte de
verdade é o arquivo.

### Regra de ouro (doc 04 §4.1, item 3)

Uma flag mecânica **não é** um diagnóstico. Rode a flag, olhe o resultado com o contexto
de `clients.notes` (briefing do cliente) e só então decida se vira diagnóstico. Uma
anomalia mecânica pode ser explicada por algo legítimo (ex.: Black Friday, mudança de
oferta) — se o briefing sugerir isso, registre a leitura contextualizada, não a flag crua.

### Seção `tracking` (order 1) — roda primeiro, sem exceção

- **TRK-01** (Discrepância Meta×GA4): chame `get_ga4_report(ad_account_id, ...)` e
  `get_metrics_series`/dados do snapshot para conversões Meta no mesmo período (30d).
  Use `analysis/reconcile.py::join_by_campaign_name_or_id` (chave primária) com fallback
  em `fallback_by_source_medium` se a junção por campanha vier vazia/inconsistente —
  isso por si é evidência de TRK-02. O `flags` retornado já classifica `TRK-01_acima`/
  `TRK-01_abaixo`. Se `ratio` estourar 2x o limiar, severidade `critico`; senão `atencao`.
- **TRK-02** (UTMs ausentes/fora do padrão): `check_trk02_utm_missing(ads)` de
  `analysis/anomalies.py`. Monte `ads` correlacionando `get_ads` (filtrado a `ACTIVE`) com
  o `url_tags` do respectivo `get_creatives`. Severidade `atencao`.
- **TRK-03** (queda súbita de conversões): `check_trk03_sudden_drop(conv_series,
  spend_series)` de `analysis/anomalies.py` — já aplica a regra completa (queda ≥50% na
  conversão E spend estável ±20%; sem spend estável, não dispara). Séries vêm de
  `get_metrics_series(metric="conversions")` e `get_metrics_series(metric="spend")`.
  `critico`.

**Se TRK-01 ou TRK-03 derem `critico`:** o relatório final abre com esse alerta e as
seções seguintes (estrutura/orçamento/criativos) são apresentadas como **condicionais a
dados possivelmente corrompidos** — não pare a auditoria, mas deixe isso explícito para
o operador em cada achado subsequente.

### Seção `estrutura` (order 2)

- **STR-01** (aprendizagem): `check_str01_learning_stuck(adset, conv_series)` de
  `analysis/anomalies.py` — passe o dict bruto de `get_adsets` (usa `start_time` e
  `learning_stage_info.status`) e a série de conversões (`get_metrics_series`) do adset.
  `atencao`.
- **STR-02** (fragmentação): `check_str02_fragmentation(daily_spend_per_active_adset,
  target_cpa)` — `daily_spend_per_active_adset` é a lista de spend médio diário (14d) de
  cada adset ATIVO com spend>0 (`get_adsets` + `get_metrics_series`); `target_cpa` vem de
  `clients.target_cpa` (via `set_active_client`/`list_clients`, ou pergunte se ausente).
  `atencao`.
- **STR-03** (campanha sem conversão): `check_str03_zero_conversion_spend(spend_14d,
  conversions_14d, min_spend_entity)` — `min_spend_entity` = gate do YAML × `target_cpa`.
  `critico`.
- **STR-04** (sobreposição de público, proxy): `check_str04_audience_overlap(adsets)` —
  monte cada item com `id`, `campaign_id`, `status` e `custom_audience_ids` (extraído de
  `targeting.custom_audiences` do `get_adsets` bruto). `atencao`, e deixe claro no
  relatório que é um proxy estrutural, não overlap medido.

### Seção `orcamento` (order 3)

Use `analysis/anomalies.py`:
- **BUD-01**: `check_bud01_cpa_anomaly(series)` sobre a série de CPA (`get_metrics_series`,
  `metric="cpa"`). Antes de aplicar, rode `check_volume_gates(...)` com os gates do YAML —
  sem volume mínimo, não dispara.
- **BUD-02**: `check_bud02_roas_anomaly(series)` sobre a série de ROAS, mesmos gates.
- **BUD-03** (distribuição de verba): `check_bud03_budget_misallocation(adsets_metrics,
  target_cpa)` — `adsets_metrics` é `[{"adset_id":..,"spend":..,"cpa":..}]` por adset
  (14d, via `get_adsets`+`get_metrics_series`). `atencao`.
- **BUD-04** (pacing): `check_bud04_pacing(amount_spent, spend_cap, daily_spend_series,
  daily_budget_sum)` — `amount_spent`/`spend_cap` de `get_account_overview`;
  `daily_spend_series` de `get_metrics_series(metric="spend")` nível conta;
  `daily_budget_sum` = soma de `daily_budget` dos adsets ativos (`get_adsets`). `atencao`.

### Seção `criativos` (order 4)

- **CRE-01**: `check_cre01_fatigue(frequency_7d, ctr_series)` de `analysis/anomalies.py`.
  `frequency_7d` vem de `get_insights`/`get_metrics_series`; `ctr_series` da série de
  `link_ctr`. Gate de impressões antes de aplicar.
- **CRE-02** (qualidade relativa): `check_cre02_low_relative_quality(ad_ctr,
  adset_ad_ctrs)` — `ad_ctr` do anúncio avaliado, `adset_ad_ctrs` = CTRs (14d) de todos
  os anúncios do mesmo conjunto. `info`.
- **CRE-03** (concentração criativa): `check_cre03_creative_concentration(ads_spend,
  frequency_7d)` — `ads_spend` = `[{"ad_id":..,"spend":..}]` dos anúncios do conjunto.
  `info`.
- **CRE-04** (parado sem entrega): `check_cre04_stalled_creative(ad_status,
  ad_effective_status, impressions_7d, adset_is_delivering)` — `adset_is_delivering` você
  infere do adset ter spend/entrega no período. `info`.

Todas as funções acima retornam um `StructuralFlag` (ou `AnomalyFlag` para BUD-01/02,
CRE-01, TRK-03) com `.triggered`, `.reason` e `.details`/`.evidence` já formatados —
use `.reason` como base do `finding` e monte `evidence` a partir de `.details`.
O mapa completo `check_id → handler` está em `analysis/anomalies.py::CHECK_HANDLERS`,
travado por teste (`tests/unit/test_checklist_coverage.py`) contra o YAML — se algum
`check_id` novo for adicionado ao checklist sem handler, a suíte falha de propósito.

### Seção `sintese` (order 5) — não gera diagnóstico

- **SYN-01**: você já deve ter chamado `query_history(kind="decisions")` e
  `query_history(kind="learnings")` na etapa 7 abaixo — confirme e cite rejeições
  anteriores relevantes no relatório.
- **SYN-02**: toda `save_recommendation` deve referenciar pelo menos um `diagnosis_id`
  real em `diagnosis_ids` — nunca uma recomendação "solta".

### Registrando cada achado

Para cada achado que vire diagnóstico, chame:

```
save_diagnosis(
  ad_account_id=...,
  check_id="BUD-01",          # o check_id do YAML, nunca inventado
  severity="atencao|critico|info",
  finding="frase objetiva do problema",
  evidence={"metric": ..., "period": ..., "value": ..., "baseline": ..., "delta_pct": ...},
  audit_run_id=<o UUID gerado na etapa 3>,
)
```

`evidence` é obrigatório e validado — sempre com número real vindo de ferramenta, nunca
de memória (regra 3 do `CLAUDE.md`). Um check que não passou no gate de volume não gera
diagnóstico — mencione no relatório (seção 7, "gates aplicados") que foi avaliado mas
sem dado suficiente, não simplesmente omita.

Checks fora do YAML que você notar (ex.: algo estranho não coberto por nenhum `check_id`):
registre com `check_id="ADHOC-<n>"` (n sequencial dentro da auditoria) e proponha, no
relatório, a inclusão como novo item do YAML — nunca invente um `check_id` de seção
existente para um achado que não é bem aquele check.

## 7. Histórico (auto, obrigatório antes de recomendar)

Antes de qualquer `save_recommendation`:

1. `query_history(kind="decisions")` — se houver rejeição anterior relacionada ao que
   você está prestes a recomendar, cite-a explicitamente ("já foi proposto em <data> e
   rejeitado porque <motivo>; recomendo de novo porque mudou <o quê>" — ou não recomende
   de novo sem justificar a mudança de contexto).
2. `query_history(kind="learnings")` — cite `epistemic_status` e escopo (cliente/geral)
   de qualquer aprendizado usado. **Nunca trate `hipotese` como fato.**

## 8. Recomendações (auto)

```
save_recommendation(
  ad_account_id=...,
  diagnosis_ids=[...],        # nunca vazio (SYN-02)
  title="...",
  rationale="...",            # por que, ancorado nos diagnósticos
  hypothesis="Se X, esperamos Y em Z dias.",
  impact=1..5, effort=1..5, risk=1..5,
  remeasure_after_days=14,    # ou outro valor com justificativa
  audit_run_id=<mesmo UUID>,
)
```

`priority_score` é calculado pela ferramenta — nunca proponha ou mencione um valor de
score antes de chamar a ferramenta.

## 9. Entrega (auto)

Renderize `prompts/relatorio_template.md` com os dados desta auditoria e grave em
`reports/<client_slug>_<data_iso>_<audit_run_id>.md`. Apresente o resumo executivo na
conversa também — o operador não deveria precisar abrir o arquivo para saber o essencial.

## 10–11. Decisão humana e registro (humano + auto)

Não avance para o registro sem decisão explícita por item. Para cada recomendação que o
operador decidir:

```
log_decision(recommendation_id=..., decision="aprovada|rejeitada|adiada",
             decided_by=<OPERATOR_NAME do .env ou nome informado>, reason="...")
```

Itens sem decisão explícita ficam `proposta` e reaparecem na próxima auditoria como
pendência — não os marque como rejeitados por omissão.

## 12. Execução manual (humano + auto)

Quando o operador informar que aplicou uma recomendação aprovada no Gerenciador de
Anúncios:

```
log_execution(recommendation_id=..., executed_by=..., executed_at="YYYY-MM-DDTHH:MM:SS",
               notes="o que foi feito manualmente", remeasure_after_days=...)
```

## 13–14. Medição e aprendizado

Tratado na etapa 0 desta mesma sessão (para pendências de auditorias passadas) — não
há nada a fazer aqui na sessão atual além do que a etapa 0 já cobriu no início.

## Lembretes permanentes (não repetir se já claro no CLAUDE.md, mas reforçar aqui)

- Nunca proponha, prepare ou tente qualquer chamada de escrita na Meta — não existe essa
  ferramenta neste servidor MCP; se o operador pedir, explique que é Fase 3+ (docs 13-15)
  e ofereça preparar o texto para execução manual.
- Nunca imprima ou peça token/credencial.
- Sessão < 15 min é a meta de referência (doc 08, gate da Semana 5) — não é um limite
  rígido nesta fase de desenvolvimento, mas é o padrão a mirar.
