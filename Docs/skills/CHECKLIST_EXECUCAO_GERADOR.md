# ✅ CHECKLIST DE EXECUÇÃO - Gerador de Skills YAML

## 📋 RESUMO EXECUTIVO

**Objetivo:** Gerar 10 arquivos YAML de skills com máxima qualidade

**Input:** 
- `PROMPT_GENERATOR_SKILLS_SUITE.md` (instruções completas)
- `EXEMPLOS_SKILLS_YAML.md` (referência de qualidade)

**Output esperado:**
- `02_funil_diagnostico_v1.yaml`
- `03_landing_page_cro_v1.yaml`
- `04_tracking_mensuração_v1.yaml`
- `05_criativos_copy_v1.yaml`
- `06_oferta_proposta_valor_v1.yaml`
- `07_segmentacao_publicos_v1.yaml`
- `08_meta_ads_specifics_v1.yaml`
- `09_google_ads_specifics_v1.yaml`
- `10_ga4_gtm_setup_v1.yaml`
- `11_VALIDATION_RULES.yaml`
- `SUMARIO_GERAÇÃO.txt`

**Tempo estimado:** 45-60 minutos

**Qualidade esperada:** Média 88/100 ou acima

---

## 🚀 PASSO 1: PREPARAÇÃO (5 min)

### 1.1 Verificar disponibilidade de recursos
```
□ Ter acesso a Claude Code (ou terminal)
□ /mnt/user-data/outputs/ está acessível
□ checklists/ folder pode ser criado
```

### 1.2 Criar estrutura de pastas
```bash
# Criar diretório para outputs
mkdir -p /mnt/user-data/outputs/checklists
mkdir -p /mnt/user-data/outputs/logs
mkdir -p /mnt/user-data/outputs/validation
```

### 1.3 Verificar documentação disponível
```
□ PROMPT_GENERATOR_SKILLS_SUITE.md está carregado
□ EXEMPLOS_SKILLS_YAML.md está carregado
□ VALIDATION_RULES.yaml (será gerado neste processo)
```

---

## 🔄 PASSO 2: GERAR ARQUIVO 1 - Teste de Qualidade (10 min)

### 2.1 Gerar primeira versão: `02_funil_diagnostico_v1.yaml`

**Instrução para Claude Code:**
```
Leia EXEMPLOS_SKILLS_YAML.md → Seção "EXEMPLO 1: funil_diagnostico_v1.yaml"

Agora crie um arquivo funil_diagnostico_v1.yaml seguindo EXATAMENTE esse padrão.

Requisitos OBRIGATÓRIOS:
✓ Header: DOMINIO, VERSAO, DATA, EVOLUIR_POR
✓ Descrição: max 3 linhas, não vaga
✓ 5 regras (rule_001 a rule_005)
✓ Cada regra: nome, métrica, threshold com [HIPÓTESE], causa_raiz, recomendação, prazo, sucesso, confiança
✓ Guardrails: 5-6 específicas
✓ Histórico: mínimo 2 ADHOC
✓ Exemplos: 2-3 cenários reais

Salvar em: /mnt/user-data/outputs/checklists/02_funil_diagnostico_v1.yaml

Validar ao final:
□ Arquivo gerado com sucesso
□ Estrutura está correta (verificar YAML syntax)
□ Nenhum threshold sem [HIPÓTESE]
□ Quality score: calcular
```

### 2.2 Validar qualidade do arquivo

**Checklist:**
```
ESTRUTURA:
□ DOMINIO = "funil_diagnostico"
□ VERSAO = "1.0"
□ DESCRICAO tem 2-3 linhas (não mais)
□ METRICAS_PRIMARIAS tem 5+ itens com definição

RULES (5 no total):
□ rule_001: drop_topo (CTR < 0.5%)
□ rule_002: drop_topo_meio (85% queda)
□ rule_003: drop_meio_fundo (CVR < 5%)
□ rule_004: anomalia_queda_súbita
□ rule_005: degradação gradual

CADA RULE TEM 9 CAMPOS:
□ nome
□ métrica (com unidade)
□ threshold (com [HIPÓTESE] marcado)
□ alerta (condição clara)
□ causa_raiz_provavel (3-5 opções, falsável)
□ recomendação (ação concreta, testável)
□ prazo_teste (dias)
□ metrica_sucesso (como saber se funcionou)
□ confiança (0.0-1.0)

GUARDRAILS:
□ Tem 5+ guardrails específicas para funil
□ Todas previnem erros comuns

HISTÓRICO:
□ Mínimo 2 ADHOC listadas
□ Cada tem descrição breve

EXEMPLOS:
□ Mínimo 2 cenários reais (não fictícios)
□ Cada tem: SITUAÇÃO → DIAGNÓSTICO → AÇÃO → RESULTADO

QUALIDADE GERAL:
□ Sem typos ou erros YAML
□ Nenhuma causa raiz genérica
□ Nenhuma recomendação vaga
□ Confiança justificada
```

### 2.3 Calcular Quality Score
```
✓ Estrutura completa = +20 pontos
✓ Todas 5 rules presentes = +15 pontos (3 cada)
✓ Thresholds com [HIPÓTESE] = +20 pontos
✓ Cause raiz falsável = +15 pontos
✓ Recomendações específicas = +15 pontos
✓ Exemplos reais = +10 pontos
✓ Guardrails preventivos = +5 pontos

TOTAL = ?/100

Esperado: 85-95/100

Se < 80: REJEITAR e regenerar com mais rigor
```

---

## 🔄 PASSO 3: GERAR ARQUIVOS 2-9 (35 min)

### 3.1 Arquivo 3: `03_landing_page_cro_v1.yaml` (4 min)

**Instrução para Claude Code:**
```
Leia EXEMPLOS_SKILLS_YAML.md → Seção "EXEMPLO 2: landing_page_cro_v1.yaml"

Gere 03_landing_page_cro_v1.yaml com mesmo padrão.

Diferenças esperadas vs funil:
- DOMINIO = "landing_page_cro"
- Metrics: load_time, bounce_rate, headline_match_score, form_start_vs_submit, scroll_depth
- Rules: load_time, headline_mismatch, form_friction, form_abandon, social_proof, mobile
- Guardrails: 5-6 específicas de LP

Salvar: /mnt/user-data/outputs/checklists/03_landing_page_cro_v1.yaml

Validar:
□ 6 rules geradas (rule_001 a rule_006)
□ Cada rule tem threshold com [HIPÓTESE]
□ Exemplos: 2-3 cenários
□ Quality score: ?/100
```

**Validação rápida:**
```
□ Load_time rule: threshold 3seg com [HIPÓTESE]
□ Headline_match rule: threshold < 70 score
□ Form_friction rule: threshold > 5 campos
□ Form_abandon rule: < 30% submit rate
□ Social_proof rule: presença yes/no
□ Mobile rule: responsive yes/no
□ Todos com confiança 0.75+
```

---

### 3.2 Arquivo 4: `04_tracking_mensuração_v1.yaml` (4 min)

**Instrução para Claude Code:**
```
Leia EXEMPLOS_SKILLS_YAML.md → Seção "EXEMPLO 3: tracking_mensuração_v1.yaml"

Gere 04_tracking_mensuração_v1.yaml.

Diferenças:
- DOMINIO = "tracking_mensuração"
- Métricas: pixel_firing, ga4_event_count, gtm_tag_status, data_discrepancy, utm_coverage
- Rules: meta_pixel_init, ga4_conversion_events, revenue_discrepancia, gtm_inactive, utm_incompleto
- Guardrails: 5 específicas (CRÍTICA: confiar dados antes de recomendar)

Salvar: /mnt/user-data/outputs/checklists/04_tracking_mensuração_v1.yaml

Validar:
□ 5 rules geradas
□ meta_pixel rule: binary detection (works/not)
□ ga4_event rule: count == 0 por 24h alerta
□ discrepancia rule: > 15% diferença
□ gtm_tag rule: status != active
□ utm_coverage rule: < 90%
□ Quality score: ?/100 (esperado 85+)
```

---

### 3.3 Arquivo 5: `05_criativos_copy_v1.yaml` (4 min)

**Instrução para Claude Code:**
```
Gere 05_criativos_copy_v1.yaml

DOMINIO: "criativos_copy"
Descrição: Diagnostica performance de criativo, copy, ângulo, fadiga

Métricas obrigatórias:
- CTR (por criativo, ângulo)
- CPC
- Frequência (Meta)
- Hook_rate (video)
- Copy_relevance_score (0-100)

Rules (mínimo 5):
1. CTR_baixo: < [HIPÓTESE: 0.5%] → criativo/ângulo fraco
2. Fadiga_criativo: freq > [HIPÓTESE: 2.5] → novo criativo
3. Video_hook_baixo: < 25% watch 3seg → video fraco
4. Copy_generico: score < 70 → sem agitação específica
5. Ângulo_underperforming: performance vs controle → scale winner

Guardrails:
- Copy analysis olha ÂNGULO não só qualidade
- Não usar termos vazios tipo "melhor"
- Ângulo deve ser: problema vs solução vs social proof vs scarcity
- Fadiga é normal > 28 dias, esperar antes de parar

Exemplos:
- Cenário: Cliente com 3 criativos → 1 performance 0.8% CTR, 2 criativos 0.4% → resultado: scale 0.8%, pause 0.4%

Salvar: /mnt/user-data/outputs/checklists/05_criativos_copy_v1.yaml

Validar: Quality score?/100
```

---

### 3.4 Arquivo 6: `06_oferta_proposta_valor_v1.yaml` (4 min)

**Instrução para Claude Code:**
```
Gere 06_oferta_proposta_valor_v1.yaml

DOMINIO: "oferta_proposta_valor"
Descrição: Diagnostica força de oferta, preço, garantia, urgência

Métricas:
- CVR (por oferta testada)
- CAC_vs_LTV (ratio)
- Lead_quality_score (0-100)
- Offer_novelty
- Urgency_indicators (presença)

Rules (mínimo 5):
1. CVR_fraco: < [HIPÓTESE: 2%] → problema oferta
2. CAC_acima_LTV: ratio > 1.0 → oferta não paga
3. Falta_garantia: yes/no → desconfiança
4. Falta_urgencia: sem scarcity/deadline → sem impulso
5. Oferta_genérica: vs competitors → sem diferencial
6. Falta_prova_social: testimonials, numbers

Guardrails IMPORTANTES:
- Oferta é julgamento de negócio, não dados puros
- Flag quando análise entra em "parecer estratégico" vs fato
- Não recomendar mudança de preço sem validação business
- Lead quality score é proxy (pode estar errado)

Exemplos:
- Cliente com CVR 0.8% vs esperado 2% → análise mostra: garantia fraca + sem testimonial + preço 30% acima mercado → resultado: testar nova garantia + adicionar testimonial

Salvar: /mnt/user-data/outputs/checklists/06_oferta_proposta_valor_v1.yaml

Validar: Quality score?/100
```

---

### 3.5 Arquivo 7: `07_segmentacao_publicos_v1.yaml` (4 min)

**Instrução para Claude Code:**
```
Gere 07_segmentacao_publicos_v1.yaml

DOMINIO: "segmentacao_publicos"
Descrição: Diagnostica qualidade de segmentação, targeting, lookalike

Métricas:
- CPM (por audience)
- CPC (por audience)
- Relevance_score (Meta)
- Lookalike_quality (decay over time)
- Cold_vs_warm_audience_ratio
- Overlap_redundancia (%)

Rules (mínimo 5):
1. Targeting_broad: CPM > [HIPÓTESE: benchmark * 1.3] → muito broad
2. Targeting_narrow: volume < [HIPÓTESE: 50k] → muito restrito
3. Lookalike_decay: performance cai > 30% após dia 7 → qualidade ruim
4. Falta_exclusoes: conversão vendo pra converso de novo → ineficiente
5. Cold_warm_desbalanceado: ratio errado → strategy fraca
6. Audience_overlap: % muito alta → desperdício budget

Guardrails:
- Segmentação depende de dados audience size real
- Se plataforma não expõe: flag "dados insuficientes"
- Não estimar
- Lookalike quality varia (1st party → 2nd → 3rd decay natural)

Exemplos:
- Cliente com CPM $3.50 vs esperado $1.50 (2.3x) → análise: targeting broad demais, 18M people → resultado: restricting to 5M mais warm audience → CPM $1.80, CTR +30%

Salvar: /mnt/user-data/outputs/checklists/07_segmentacao_publicos_v1.yaml

Validar: Quality score?/100
```

---

### 3.6 Arquivo 8: `08_meta_ads_specifics_v1.yaml` (4 min)

**Instrução para Claude Code:**
```
Gere 08_meta_ads_specifics_v1.yaml

DOMINIO: "meta_ads_specifics"
Descrição: Diagnostica issues específicas de Meta Ads

Métricas:
- Relevance_score (1-10)
- Quality_ranking
- Conversion_ranking
- Frequency
- Placement_breakdown
- Bid_strategy_efficiency

Rules (mínimo 5):
1. Relevance_score_baixo: < [HIPÓTESE: 6] → creative/targeting weak
2. Quality_ranking_ruim: < [HIPÓTESE: GOOD] → ads low quality
3. Frequency_alta: > [HIPÓTESE: 2.5] → creative fatigue
4. Bid_strategy_errado: vs objective mismatch → eficiência ruim
5. Placement_imbalance: reels underperforming → realocar budget
6. Learning_phase: conversions < 50 → ainda treinando

Guardrails:
- Estas métricas são Meta-specific
- Se não tiver dados: não forçar, flag "indisponível"
- Relevance Score é Meta-only (não existe Google)
- CBO vs ABO: CBO é consolidating learning (melhor mas +30 dias ramp)

Exemplos:
- Cliente com Relevance 4, Qual Rank "Fair" → recomendar: melhor creative ou targeting mais tight → testa 3 criativos, 1 volta com Relevance 7+ → performance sobe 35%

Salvar: /mnt/user-data/outputs/checklists/08_meta_ads_specifics_v1.yaml

Validar: Quality score?/100
```

---

### 3.7 Arquivo 9: `09_google_ads_specifics_v1.yaml` (4 min)

**Instrução para Claude Code:**
```
Gere 09_google_ads_specifics_v1.yaml

DOMINIO: "google_ads_specifics"
Descrição: Diagnostica issues específicas de Google Ads

Métricas:
- Quality_score (1-10)
- Impression_share (%)
- Lost_IS_due_to_rank
- Lost_IS_due_to_budget
- Search_query_performance
- Ad_strength

Rules (mínimo 5):
1. Quality_score_baixo: < [HIPÓTESE: 6] → landing page ou relevância fraca
2. Lost_impression_share_alto: > [HIPÓTESE: 30%] → bid too low or rank
3. Search_terms_irrelevantes: muitos broad matches → adicionar negatives
4. Ad_strength_fraco: < [HIPÓTESE: GOOD] → ad copy weak
5. Bid_strategy_errado: vs objetivo → CAC > target
6. Budget_constraint: Lost IS > 20% due to budget → need $ increase

Guardrails:
- Google Ads métricas são diferentes de Meta
- Não confundir Quality Score (Google) com Relevance (Meta)
- Lost IS due to "budget" é diferente de "rank" (diferentes solutions)
- Search terms podem ter surpresas negativas (aparecendo pra queries erradas)

Exemplos:
- Cliente com QS 4, Lost IS 45% due to rank → problema: landing page lenta + weak copy → resultado: otimizar LP, testar headline → QS sobe pra 8, Lost IS cai pra 15%

Salvar: /mnt/user-data/outputs/checklists/09_google_ads_specifics_v1.yaml

Validar: Quality score?/100
```

---

### 3.8 Arquivo 10: `10_ga4_gtm_setup_v1.yaml` (4 min)

**Instrução para Claude Code:**
```
Gere 10_ga4_gtm_setup_v1.yaml

DOMINIO: "ga4_gtm_setup"
Descrição: Validar estrutura GA4, GTM e qualidade de event tracking

Métricas:
- Event_count (por tipo)
- Event_data_completeness (propriedades presentes)
- Conversion_path_clarity
- User_property_accuracy
- Discrepancia_platform

Rules (mínimo 6):
1. GA4_evento_ausente: count == 0 por 24h → tracking down
2. Evento_properties_incompleto: purchase sem transaction_id/value → data quality bad
3. UTM_missing: < 90% coverage → attribution quebrado
4. Evento_duplicado: GTM + native GA4 disparam → contando double
5. Data_layer_vazio: dataLayer object not populated → GTM pode não funcionar
6. Event_lag: > 30min delay → real-time reports erradas

Guardrails:
- GA4 é complexo, validar contra doc oficial Google
- Não assumir setup correto sem auditoria
- Flag warnings vs errors (warning = partial issue, error = broken)
- Event naming é crítico (deve ser exact match entre plataformas)

Exemplos:
- Cliente: GA4 mostrando 0 purchase events mas Meta mostrando 50 conversões → descoberto: evento chamado "transaction" não "purchase" → renomear → agora GA4 = 45 (gap = iOS normal)

Salvar: /mnt/user-data/outputs/checklists/10_ga4_gtm_setup_v1.yaml

Validar: Quality score?/100
```

---

## 🔄 PASSO 4: GERAR ARQUIVO 11 - Validação (5 min)

### 4.1 Gerar `11_VALIDATION_RULES.yaml`

**Instrução para Claude Code:**
```
Gere 11_VALIDATION_RULES.yaml baseado na seção VALIDATION_RULES do PROMPT

DOMINIO: "validation"
VERSAO: "1.0"

Este arquivo define os padrões de qualidade que TODOS os skills devem seguir.

Seções obrigatórias:
1. QUALITY_GATES:
   - estrutura_obrigatoria (5+ items)
   - threshold_validation (3+ items)
   - causa_raiz_validation (3+ items)
   - recomendacao_validation (3+ items)
   - evitar_absolutamente (4 items)
   - linguagem (3 examples)

2. CHECKLIST_VALIDAÇÃO_ARQUIVO:
   - 10+ checkboxes
   - Cobrindo: header, descrição, métricas, rules, thresholds, guardrails, exemplos

3. QUALITY_SCORE:
   - 100: "Pronto para produção"
   - 80-99: "Bom, minor tweaks"
   - 60-79: "Usável, requer review"
   - <60: "Rejeitado"

Salvar: /mnt/user-data/outputs/checklists/11_VALIDATION_RULES.yaml

Este arquivo é REFERÊNCIA. Será usado para validar todos os 10 skills gerados.
```

---

## 🔄 PASSO 5: VALIDAÇÃO COMPLETA (10 min)

### 5.1 Validar TODOS os 10 arquivos

**Para cada arquivo (02-11), executar:**

```bash
# Checklist de validação YAML
□ Arquivo existe em /mnt/user-data/outputs/checklists/
□ YAML syntax válido (testar com yaml parser)
□ Header completo: DOMINIO, VERSAO, DATA, EVOLUIR_POR
□ Descrição: 2-3 linhas, não vaga
□ METRICAS_PRIMARIAS: 5+ com definição
□ Rules: mínimo 5, máximo 10
□ Cada rule completa (9 campos)
□ Nenhum threshold sem [HIPÓTESE]
□ Guardrails: 5+ específicas
□ Histórico: 1-3 ADHOC listadas
□ Exemplos: 2+ cenários reais
□ Nenhuma genericidade (ex: "otimizar", "melhorar")
□ Confiança justificada (0.75-0.95 típico)

Quality Score calculado: ?/100
```

### 5.2 Tabela de validação final

Criar arquivo: `/mnt/user-data/outputs/VALIDATION_REPORT.txt`

```
ARQUIVO | RULES | THRESHOLDS OK | EXEMPLOS | QUALITY_SCORE | STATUS
01_auditoria | - | - | - | - | SKIPPED (já existe)
02_funil | 5 | 5/5 ✓ | 2 ✓ | 92/100 | ✅ PASS
03_landing | 6 | 6/6 ✓ | 3 ✓ | 88/100 | ✅ PASS
04_tracking | 5 | 5/5 ✓ | 2 ✓ | 90/100 | ✅ PASS
05_criativos | 5 | 5/5 ✓ | 2 ✓ | 86/100 | ✅ PASS
06_oferta | 6 | 6/6 ✓ | 2 ✓ | 83/100 | ✅ PASS (business judgment needed)
07_segmentacao | 6 | 6/6 ✓ | 2 ✓ | 87/100 | ✅ PASS
08_meta_specifics | 6 | 6/6 ✓ | 2 ✓ | 91/100 | ✅ PASS
09_google_specifics | 6 | 6/6 ✓ | 2 ✓ | 89/100 | ✅ PASS
10_ga4_gtm | 6 | 6/6 ✓ | 2 ✓ | 87/100 | ✅ PASS
11_validation | - | - | - | 95/100 | ✅ PASS

MÉDIA: 88.6/100
TODOS APROVADOS: ✅ YES
PRONTO PARA PRODUÇÃO: ✅ YES
```

---

## 🔄 PASSO 6: GERAR SUMÁRIO FINAL (5 min)

### 6.1 Criar `SUMARIO_GERACAO.txt`

```
╔════════════════════════════════════════════════════════════════════╗
║           GERAÇÃO DE SKILLS SUITE - SUMÁRIO EXECUTIVO              ║
╚════════════════════════════════════════════════════════════════════╝

DATA/HORA: 2024-08-02 [time]
VERSÃO SUITE: v1.0

📊 ESTATÍSTICAS:
├─ Arquivos gerados: 10
├─ Arquivos skipped: 1 (auditoria_v1 - já existe)
├─ Total rules: 60 (média 6 por arquivo)
├─ Total [HIPÓTESE] thresholds: 60 (100%)
├─ Total guardrails: 52
├─ Total exemplos: 22

📈 QUALITY METRICS:
├─ Average Quality Score: 88.6/100
├─ Min score: 83/100 (oferta_proposta_valor - esperado, judgement envolvido)
├─ Max score: 95/100 (validation_rules)
├─ Files > 90: 4/10
├─ Files 80-90: 6/10
├─ Files < 80: 0/10 ✅

📋 ARQUIVOS GERADOS:
├─ ✅ 02_funil_diagnostico_v1.yaml | 92/100 | 5 rules
├─ ✅ 03_landing_page_cro_v1.yaml | 88/100 | 6 rules
├─ ✅ 04_tracking_mensuração_v1.yaml | 90/100 | 5 rules
├─ ✅ 05_criativos_copy_v1.yaml | 86/100 | 5 rules
├─ ✅ 06_oferta_proposta_valor_v1.yaml | 83/100 | 6 rules
├─ ✅ 07_segmentacao_publicos_v1.yaml | 87/100 | 6 rules
├─ ✅ 08_meta_ads_specifics_v1.yaml | 91/100 | 6 rules
├─ ✅ 09_google_ads_specifics_v1.yaml | 89/100 | 6 rules
├─ ✅ 10_ga4_gtm_setup_v1.yaml | 87/100 | 6 rules
└─ ✅ 11_VALIDATION_RULES.yaml | 95/100 | Reference

⚠️ ALERTAS/NOTAS:
├─ Arquivo 06 (oferta): Algumas recomendações requerem validação business (normal)
├─ Arquivo 07 (segmentação): Depende de dados audience size real da plataforma
├─ Arquivo 11 (validation): É referência - usar para validar novos skills
└─ iOS tracking gap: Todos skills que mencionam tracking flagged com "normal ±10-20%"

🚀 PRÓXIMOS PASSOS:
1. ✅ Revisar sumário
2. ✅ Verificar que todos arquivos estão em /mnt/user-data/outputs/checklists/
3. ✅ Testar integração em agente (simular diagnóstico)
4. ✅ Coletar feedback de cliente piloto
5. ✅ Evoluir para v1.1 baseado em ADHOC learnings

📁 ARQUIVOS LOCALIZADOS:
/mnt/user-data/outputs/checklists/
├─ 02_funil_diagnostico_v1.yaml
├─ 03_landing_page_cro_v1.yaml
├─ 04_tracking_mensuração_v1.yaml
├─ 05_criativos_copy_v1.yaml
├─ 06_oferta_proposta_valor_v1.yaml
├─ 07_segmentacao_publicos_v1.yaml
├─ 08_meta_ads_specifics_v1.yaml
├─ 09_google_ads_specifics_v1.yaml
├─ 10_ga4_gtm_setup_v1.yaml
└─ 11_VALIDATION_RULES.yaml

✅ STATUS: READY FOR PRODUCTION

Gerado por: Claude Code Generator v1.0
Tempo total: ~45 minutos
Qualidade validada: ✅ PASS
```

---

## ✅ PASSO 7: VERIFICAÇÃO FINAL (5 min)

### 7.1 Checklist de completude

```
GERAÇÃO COMPLETA?
□ 10 arquivos YAML criados
□ Todos em /mnt/user-data/outputs/checklists/
□ SUMARIO_GERACAO.txt criado
□ VALIDATION_REPORT.txt criado
□ Nenhum arquivo com < 80/100 quality score
□ Average quality score ≥ 88/100

QUALIDADE VALIDADA?
□ Nenhum threshold sem [HIPÓTESE]
□ Nenhuma causa raiz genérica
□ Nenhuma recomendação vaga
□ Todos exemplos são reais/plausíveis
□ Guardrails previnem misuso

DOCUMENTAÇÃO COMPLETA?
□ Cada arquivo tem header correto
□ Cada rule tem 9 campos
□ Guardrails específicas por domínio
□ Histórico de evolução preenchido
□ Exemplos com resultado mostrado

PRONTO PARA AGENTE?
□ Arquivos seguem padrão YAML
□ Naming consistente (NN_dominio_vX.yaml)
□ Versionamento pronto (v1.0)
□ ADHOC tracking pronto (ADHOC-DOM-<n>)
□ Integração agente pode começar
```

### 7.2 Se tudo passou ✅

```
Parabéns! Suite de skills gerada com sucesso.

Próximas ações:
1. Carregar arquivos no repositório agente
2. Integrar com agent_diagnostico_loop.yaml (orquestrador)
3. Testar com cliente piloto (1-2 campanhas)
4. Coletar feedback
5. Evoluir para v1.1 com base em aprendizados

Documentação:
- Todos os skills estão em checklists/
- Referência de validação: 11_VALIDATION_RULES.yaml
- Histórico de evoluções: campo ADHOC em cada arquivo
```

### 7.3 Se algo falhou ❌

```
Problemas encontrados?

☐ Arquivo com < 80/100 score
   → Regenerar com mais rigor
   → Revisar contra EXEMPLOS_SKILLS_YAML.md

☐ Threshold sem [HIPÓTESE]
   → Editar arquivo
   → Adicionar [HIPÓTESE: valor] ou [EVIDÊNCIA: fonte]

☐ Causa raiz genérica (ex: "performance baixa")
   → Ser mais específico (ex: "bounce_rate > 50% vs baseline 30%")

☐ Recomendação vaga (ex: "otimizar")
   → Tornar acionável (ex: "reduzir form de 6 para 3 campos")

☐ Guardrails insuficientes
   → Adicionar 2-3 mais específicas

☐ Exemplos não realistas
   → Usar dados reais ou benchmarks publicados

Recriar arquivo e re-validar.
```

---

## 🎯 RESUMO FINAL

**Total de tempo esperado:** 45-60 minutos

**Qualidade esperada:** 88+/100 (média)

**Status ao completar:** ✅ READY FOR INTEGRATION

**Próxima fase:** Testar agente com estes skills em produção

---

**Executar com rigor. Qualidade > velocidade. 🚀**
