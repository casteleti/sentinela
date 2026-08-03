# 04 — Checklist de Auditoria v1 (regras de negócio codificáveis)

> **Mudanças em relação à versão anterior (revisão de planejamento completo, 2026-07-31):**
> Resolvida a pendência do check `TRK-04` (citado como "candidato" em `05-integracao-ga4.md` mas ausente do YAML): ele **não entra na v1**, fica formalmente especificado como candidato a `v1.1` na seção 4.5, com changelog. Motivo de não entrar já na v1: seus thresholds dependem de observar `click_session_ratio` real em contas de perfis variados — exatamente o que as 3 auditorias de validação da Semana 5 (doc 08) vão produzir. Ativá-lo antes disso seria repetir o mesmo erro que a seção 4.1 já adverte (threshold sem medição própria), só que sem nem a desculpa de ser prática de mercado.

## 4.1 Princípios

1. **Todo threshold numérico abaixo é [HIPÓTESE — validar na prática].** Os valores iniciais vêm de prática comum de mercado, não de medição própria; a calibração é parte das 3 auditorias de validação (doc 08) e do ciclo de aprendizado. Ajustes são feitos **no YAML, via PR**, nunca hardcoded.
2. **Definição operacional de anomalia:** valor do dia (ou média 3d) comparado à **média móvel de referência** (7d ou 14d, excluindo o período comparado), com desvio percentual mínimo E volume mínimo. Sem volume mínimo, nenhum check dispara — evita conclusão precipitada (planejamento, 13).
3. **Anomalia ≠ diagnóstico.** `analysis/anomalies.py` produz *flags* mecânicas; o agente transforma flag em diagnóstico apenas com evidência e contexto (ex.: CPA subiu, mas é Black Friday? o briefing em `clients.notes` importa).
4. Cada item tem `check_id` estável — é a chave que liga YAML → `diagnoses.check_id` → testes de regressão (doc 09).

## 4.1b Guardrails de apresentação (`Docs/16-extensibilidade.md` §16.12)

Adotados em 2026-08-03, extraídos (com corte de SaaS/CRM/execução) de uma
especificação externa de agente de performance marketing. Não são checks
novos — são convenções de como o achado é **apresentado**, aplicáveis a
qualquer check já existente:

1. **Correlação ≠ causação.** Diagnóstico sem teste controlado (ver
   `src/analysis/significance.py`, doc 16 §16.6) usa "associado a"; "causou"
   fica reservado para quando há teste A/B avaliado com significância.
2. **Reconciliação obrigatória antes de performance.** Se `TRK-01` está em
   `critico` no mesmo ciclo, qualquer diagnóstico de performance declara
   explicitamente "confiabilidade de dado reduzida" antes de qualquer outra
   afirmação — não é só mais um item da lista, é pré-requisito declarado
   (mesmo espírito de `checklists/skills/tracking_mensuracao_v1.yaml`).
3. **Break-even sempre presente.** Qualquer menção a ROAS inclui o
   break-even calculado (`src/analysis/economics.py::assess_roas_vs_breakeven`,
   doc 16 §16.5) ou declara explicitamente que não foi possível calcular
   (`margem_liquida_pct` não informada) — nunca cita ROAS "bonito" sem essa
   checagem.
4. **Saturação declarada, não esticada.** Quando `combine_fatigue_vs_saturation`
   (`src/analysis/anomalies.py`, doc 16 §16.9) aponta `saturacao_publico`
   junto de ROAS marginal caindo, o agente para de sugerir ajuste fino e
   declara que a próxima ação precisa ser estrutural (nova oferta, novo
   público, nova etapa de funil).

## 4.2 Volumes mínimos globais (gates)

| Gate | Valor inicial | Nota |
|---|---|---|
| `min_impressions_creative` | 3.000 impressões | Abaixo disso, nenhum juízo sobre criativo **[HIPÓTESE]** |
| `min_conversions_cpa` | 8 conversões no período | Abaixo disso, CPA é ruído **[HIPÓTESE]** |
| `min_spend_entity` | 3× CPA-alvo do cliente | Gasto mínimo para julgar uma entidade **[HIPÓTESE]** |
| `min_days_series` | 7 dias de série | Para qualquer comparação com média móvel |

## 4.3 `checklists/auditoria_v1.yaml`

```yaml
version: 1
updated: 2026-07-31
gates:
  min_impressions_creative: 3000      # [HIPÓTESE — validar na prática]
  min_conversions_cpa: 8              # [HIPÓTESE]
  min_spend_entity_x_target_cpa: 3    # [HIPÓTESE]
  min_days_series: 7

sections:
  # ─────────────────────────── TRACKING (roda PRIMEIRO — planejamento §2, problema 6)
  - id: tracking
    order: 1
    checks:
      - check_id: TRK-01
        name: Discrepância Meta × GA4 (conversões)
        rule: >
          abs(conv_meta - conv_ga4) / max(conv_ga4,1) fora da faixa esperada
          no mesmo período (30d). Faixa esperada: Meta reporta 5% a 40% ACIMA
          do GA4 (modelos de atribuição diferentes).
        thresholds:
          alerta_acima: 0.40   # Meta >40% acima do GA4 → possível dupla contagem / dedup falhando  [HIPÓTESE]
          alerta_abaixo: -0.05 # Meta ABAIXO do GA4 → possível pixel/CAPI perdendo eventos          [HIPÓTESE]
        severity_map: {fora_da_faixa: atencao, fora_2x: critico}
        data: [reconcile_meta_ga4]     # doc 05
      - check_id: TRK-02
        name: UTMs ausentes ou fora do padrão
        rule: >
          Para cada anúncio ATIVO, url_tags/URL final deve conter utm_source,
          utm_medium, utm_campaign conforme padrão do cliente (regex em clients.notes
          ou default utm_source=facebook|meta).
        severity: atencao
        data: [get_creatives]
      - check_id: TRK-03
        name: Queda súbita de volume de conversões reportadas
        rule: conv diárias (3d média) < 50% da média móvel 14d, com spend estável (±20%)
        thresholds: {queda: 0.50, spend_estavel: 0.20}   # [HIPÓTESE]
        severity: critico          # dado quebrado invalida todo o resto da auditoria
        data: [get_metrics_series]

  # ─────────────────────────── ESTRUTURA
  - id: estrutura
    order: 2
    checks:
      - check_id: STR-01
        name: Conjuntos presos em aprendizagem / aprendizagem limitada
        rule: learning_stage != SUCCESS após 7 dias de veiculação, ou volume
              projetado < ~50 conversões/semana no conjunto
        severity: atencao
        data: [get_adsets, get_metrics_series]
      - check_id: STR-02
        name: Fragmentação excessiva
        rule: n_adsets_ativos com spend>0 tal que spend_médio_por_adset < 1× CPA-alvo/dia
        severity: atencao          # verba pulverizada impede sair da aprendizagem  [HIPÓTESE]
        data: [get_adsets, metrics]
      - check_id: STR-03
        name: Campanhas ativas sem conversão no evento principal
        rule: spend > min_spend_entity E conversions == 0 em 14d
        severity: critico
      - check_id: STR-04
        name: Sobreposição/canibalização de público (proxy)
        rule: >
          Mesmos custom_audience_ids (ou mesmo targeting_summary hash) em ≥2 conjuntos
          ATIVOS simultâneos na mesma campanha/objetivo. (A API não expõe % de overlap;
          este é um proxy estrutural — o overlap real é verificado manualmente na UI.)
        severity: atencao
        data: [get_adsets]

  # ─────────────────────────── ORÇAMENTO E DESEMPENHO
  - id: orcamento
    order: 3
    checks:
      - check_id: BUD-01
        name: CPA em anomalia
        rule: cpa_3d > (1 + limiar) × média_móvel_14d, com gates de volume
        thresholds: {limiar: 0.30, dias_persistencia: 3}   # +30% por 3 dias  [HIPÓTESE]
        severity_map: {limiar: atencao, "limiar*2": critico}
      - check_id: BUD-02
        name: ROAS em anomalia
        rule: roas_3d < (1 − 0.25) × média_móvel_14d, mesmos gates            # [HIPÓTESE]
        severity: atencao
      - check_id: BUD-03
        name: Distribuição de verba vs. desempenho
        rule: >
          share_de_spend de conjuntos com CPA > 1.5× CPA-alvo ≥ 30% do total 14d
          → verba mal distribuída
        thresholds: {cpa_ratio: 1.5, share_max: 0.30}      # [HIPÓTESE]
        severity: atencao
      - check_id: BUD-04
        name: Pacing / teto de gasto
        rule: amount_spent ≥ 90% de spend_cap, ou gasto diário < 60% do daily_budget
              somado (subentrega) por 3 dias
        thresholds: {cap: 0.90, subentrega: 0.60}          # [HIPÓTESE]
        severity: atencao

  # ─────────────────────────── CRIATIVOS
  - id: criativos
    order: 4
    checks:
      - check_id: CRE-01
        name: Fadiga de anúncio
        rule: >
          frequency_7d > 3.5 E ctr_link_3d < (1 − 0.30) × média_móvel_14d do próprio
          anúncio, com gate de impressões
        thresholds: {freq: 3.5, queda_ctr: 0.30}           # [HIPÓTESE — depende de nicho e funil]
        severity: atencao
      - check_id: CRE-02
        name: Criativo de baixa qualidade relativa
        rule: >
          ctr_link do anúncio < 50% da mediana dos anúncios do MESMO conjunto (14d),
          com gate de impressões — comparação interna, não benchmark externo
        thresholds: {ratio_mediana: 0.50}                  # [HIPÓTESE]
        severity: info
      - check_id: CRE-03
        name: Concentração criativa
        rule: 1 anúncio com ≥ 80% do spend do conjunto E frequency_7d > 3
        thresholds: {share: 0.80, freq: 3.0}               # [HIPÓTESE]
        severity: info
      - check_id: CRE-04
        name: Criativos parados (sem entrega)
        rule: anúncio ACTIVE com impressões_7d < 100 dentro de conjunto que entrega
        severity: info

  # ─────────────────────────── SÍNTESE
  - id: sintese
    order: 5
    checks:
      - check_id: SYN-01
        name: Consulta obrigatória ao histórico
        rule: query_history(decisions, learnings) executada; rejeições anteriores citadas
        severity: processo
      - check_id: SYN-02
        name: Toda recomendação ancorada em diagnóstico
        rule: recommendation_diagnoses não-vazio para 100% das recomendações
        severity: processo
```

## 4.4 Como o agente consome o checklist (contrato com `prompts/auditoria.md`)

1. Carrega o YAML; executa as seções em `order` (tracking primeiro — se TRK-03/TRK-01 derem `critico`, o relatório declara os demais achados como **condicionais a dados possivelmente corrompidos**).
2. Para cada check: chama as ferramentas em `data`, pede a `analysis/anomalies.py` a flag mecânica, decide se vira diagnóstico (com contexto do briefing), e chama `save_diagnosis` com `check_id` e `evidence` completo.
3. Checks `processo` não geram diagnóstico — são auto-verificação do fluxo.
4. Nenhum check fora do YAML: se o agente notar algo não coberto, registra com `check_id: ADHOC-<n>` e propõe, no relatório, a inclusão do novo check no YAML (evolução versionada do conhecimento — planejamento, camada 2 da memória).

## 4.5 Candidatos a `v1.1` — ainda não ativos

Checks identificados durante a especificação, mas deliberadamente fora da v1 por dependerem de dado de calibração que só existe depois da Semana 5 (doc 08) ou de decisão ainda aberta. Não fazem parte do `checklists/auditoria_v1.yaml` executável; ficam documentados aqui para não se perderem e para que `check_id` já esteja reservado (evita reuso acidental do id).

```yaml
# candidatos_v1.1:  (NÃO carregado por prompts/auditoria.md; apenas referência)
  - check_id: TRK-04
    name: Cliques Meta sem sessão correspondente no GA4
    rule: >
      clicks_meta muito maior que sessions_ga4 no mesmo período (ratio baixo,
      ver doc 05 §5.4) — indício de UTM quebrada, redirect que perde parâmetros,
      página lenta, ou tag GA4 ausente na LP.
    thresholds:
      click_session_ratio_min: 0.70   # [HIPÓTESE — sem dado próprio ainda; candidato]
    severity: atencao
    data: [reconcile_meta_ga4]
    status: candidato_v1.1
    motivo_de_nao_ativar: >
      Requer observar a distribuição real de click_session_ratio em contas de
      perfis distintos (e-commerce vs. geração de leads têm páginas e funis muito
      diferentes) antes de fixar um piso — é exatamente o que as 3 auditorias de
      validação da Semana 5 (doc 08) produzem como efeito colateral. Ativar em v1
      seria repetir, sem base nenhuma, o mesmo erro que a seção 4.1 já adverte
      para os thresholds que TÊM ao menos justificativa de prática de mercado.
```

**Changelog do checklist:**

| Versão | Data | Mudança |
|---|---|---|
| 1.0 | (Semana 3, doc 08) | Versão inicial — seções tracking/estrutura/orçamento/criativos/síntese, todos os thresholds `[HIPÓTESE]` |
| 1.1 (planejada) | Semana 6 (doc 08) ou quando houver dado suficiente | Calibração dos thresholds v1.0 com base nas 3 auditorias de validação; possível ativação de `TRK-04` se `click_session_ratio` mostrar-se um sinal consistente entre as 3 contas testadas; remoção do marcador `[HIPÓTESE]` apenas dos valores efetivamente calibrados (regra já definida no DoD da Semana 6) |
