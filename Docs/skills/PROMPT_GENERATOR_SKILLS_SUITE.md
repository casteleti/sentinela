# 🚀 SUPER PROMPT: Gerador de Skills Suite (YAML)

## OBJETIVO
Gerar 10 arquivos YAML de skills/checklists estruturados, modulares e versionados que funcionem como base de conhecimento para agente autônomo de mídia paga.

**Output esperado:** 10 arquivos .yaml + 1 arquivo de validação + 1 sumário

---

## 📋 LISTA COMPLETA DE ARQUIVOS A GERAR

```
checklists/
├─ 01_auditoria_v1.yaml (JÁ EXISTE - não regenerar)
├─ 02_funil_diagnostico_v1.yaml ← GERAR
├─ 03_landing_page_cro_v1.yaml ← GERAR
├─ 04_tracking_mensuração_v1.yaml ← GERAR
├─ 05_criativos_copy_v1.yaml ← GERAR
├─ 06_oferta_proposta_valor_v1.yaml ← GERAR
├─ 07_segmentacao_publicos_v1.yaml ← GERAR
├─ 08_meta_ads_specifics_v1.yaml ← GERAR
├─ 09_google_ads_specifics_v1.yaml ← GERAR
├─ 10_ga4_gtm_setup_v1.yaml ← GERAR
└─ VALIDATION_RULES.yaml ← GERAR (validação de qualidade)
```

---

## 🏗️ ESTRUTURA OBRIGATÓRIA (Todos os arquivos)

```yaml
# Cabeçalho mandatório
DOMINIO: "nome_do_dominio"
VERSAO: "1.0"
DATA_CRIACAO: "2024-08-02"
ULTIMO_UPDATE: "2024-08-02"
EVOLUIR_POR: "[ADHOC-{DOMINIO}-<n>]"

DESCRICAO: >
  [Explicar O QUE este skill detecta, não COMO aplicar]
  [Max 3 linhas]

RESPONSABILIDADE: 
  - [Métrica primária que monitora]
  - [Métrica primária que monitora]
  - [Max 3 items]

QUANDO_USAR:
  condicao: "[Quando agente deve carregar este skill]"
  exemplo: "[Situação real]"

METRICAS_PRIMARIAS:
  - metrica_1: "definição e unidade"
  - metrica_2: "definição e unidade"

REGRAS:
  rule_<n>:
    nome: "descritivo"
    metrica: "[qual mede]"
    threshold: "[HIPÓTESE: valor]"
    alerta: "[condicao de alerta]"
    causa_raiz_provavel: "[não diagnóstico solto, evidência específica]"
    recomendacao: "[ação concreta, testável]"
    prazo_teste: "[dias até medir resultado]"
    metrica_sucesso: "[como saber se funcionou]"
    evoluiu_por: "[ADHOC-DOMINIO-<n> ou N/A se v1]"
    confianca: "[0.0-1.0, baseado em evidência]"

GUARDRAILS:
  - "Não inventar threshold sem [HIPÓTESE]"
  - "Toda causa raiz deve ser falsável"
  - "Toda recomendação deve ter métrica de sucesso"
  - "Não usar adjetivos genéricos (melhor, otimizar)"

HISTORICO_EVOLUÇÕES:
  - ADHOC-DOMINIO-001: "breve descrição"
  - ADHOC-DOMINIO-002: "breve descrição"

EXEMPLOS_APLICACAO:
  - cenario_1: "Situação real → Diagnóstico → Ação"
  - cenario_2: "Situação real → Diagnóstico → Ação"
```

---

## 📄 ESPECIFICAÇÃO POR ARQUIVO

### **02_funil_diagnostico_v1.yaml**

**PROPÓSITO:** Identificar em qual estágio do funil está o problema (topo/meio/fundo)

**METRICAS_PRIMARIAS:**
- impressões (topo)
- cliques (topo→meio)
- leads (meio→fundo)
- conversões (fundo)
- revenue (fundo)

**REGRAS_OBRIGATORIAS:**
- Detectar drop-off entre estágios
- Calcular percentual de queda
- Identificar estágio quebrado (onde > 40% drop)
- Comparar vs baseline historical
- Flag se padrão é anômalo (vs histórico do cliente)

**GUARDRAIL:** Nunca diagnosticar sem dados de TODOS os 3 estágios. Se falta um, avisar.

---

### **03_landing_page_cro_v1.yaml**

**PROPÓSITO:** Diagnosticar fricção, load, mismatch e otimizações em landing page

**METRICAS_PRIMARIAS:**
- bounce_rate
- load_time_segundos
- headline_match_adcopy (0-100 score)
- form_start_vs_submit_ratio
- scroll_depth
- mobile_friendly (true/false)

**REGRAS_OBRIGATORIAS:**
- Verificar load_time > [HIPÓTESE: 3seg]
- Verificar bounce_rate vs benchmark vertical
- Verificar form_fields_count vs [HIPÓTESE: 5 máx]
- Verificar headline match com ad copy (0-100)
- Verificar prova social (presença yes/no)
- Verificar mobile design (yes/no)
- Detectar form abandonment pattern

**GUARDRAIL:** Não recomendar sem ver página real (da GA4 ou armazenado). Score headline_match deve ser manual ou via pixel/GTM data.

---

### **04_tracking_mensuração_v1.yaml**

**PROPÓSITO:** Validar infraestrutura de tracking (pixels, GA4, GTM, Conversions API)

**METRICAS_PRIMARIAS:**
- pixel_firing (Meta, Google, GA4)
- ga4_event_count (por tipo)
- gtm_tag_status (active/inactive)
- data_discrepancy (Meta spend vs GA4 revenue)
- ios_conversion_modeling_enabled (true/false)

**REGRAS_OBRIGATORIAS:**
- Verificar Meta pixel iniciando
- Verificar GA4 ViewContent, AddToCart, Purchase events
- Verificar GTM tags carregando
- Validar UTM structure (source, medium, campaign, content, term)
- Detectar discrepância > [HIPÓTESE: 15%] entre plataformas
- Detectar iOS conversion API gap
- Verificar Conversions API ativa (Meta)

**GUARDRAIL:** Tracking é base — se não confia nos dados, nenhuma recomendação é válida. Flag isso explicitamente.

---

### **05_criativos_copy_v1.yaml**

**PROPÓSITO:** Diagnosticar performance de criativo, copy, ângulo, fadiga

**METRICAS_PRIMARIAS:**
- CTR (por criativo, por ângulo)
- CPC (por criativo)
- Frequência (Meta)
- Hook_rate (primeiros 3seg video)
- Copy_relevance_score (0-100)

**REGRAS_OBRIGATORIAS:**
- Detectar fadiga (freq > [HIPÓTESE: 2.5])
- Detectar CTR abaixo benchmark (< [HIPÓTESE: 0.5%])
- Detectar ângulo underperforming vs controle
- Detectar video hook baixo (< 25% watch rate 3seg)
- Detectar copy genérico (sem agitação específica)
- Comparar criativo novo vs histórico (learning)
- Flag formato: video vs static performance

**GUARDRAIL:** Copy analysis deve olhar para ÂNGULO (problema vs solução vs social proof vs scarcity), não só qualidade textual. Não usar termos vazios tipo "melhor copy".

---

### **06_oferta_proposta_valor_v1.yaml**

**PROPÓSITO:** Diagnosticar força da oferta, preço, garantia, urgência, competitividade

**METRICAS_PRIMARIAS:**
- CVR (por oferta testada)
- CAC_vs_LTV (ratio)
- Lead_quality_score (0-100)
- Offer_novelty (new vs proven)
- Urgency_indicators (presença: sim/não)

**REGRAS_OBRIGATORIAS:**
- Verificar se CVR < [HIPÓTESE: 2%] = problema de oferta
- Verificar se CAC > LTV = oferta não paga
- Detectar falta de garantia (yes/no)
- Detectar falta de urgência (scarcity/deadline)
- Detectar oferta genérica vs competidores
- Detectar prova social (testimonials, numbers, etc)
- Comparar preço vs mercado (se info disponível)

**GUARDRAIL:** Oferta é julgamento de negócio, não dados puros. Flag quando análise entra em "parecer estratégico" vs fato. Não recomendar mudança de preço sem validação business.

---

### **07_segmentacao_publicos_v1.yaml**

**PROPÓSITO:** Diagnosticar qualidade de segmentação, targeting, lookalike, exclusões

**METRICAS_PRIMARIAS:**
- CPM (por audience segment)
- CPC (por audience segment)
- Relevance_score (Meta)
- Lookalike_quality (decay over time)
- Cold_vs_warm_audience_ratio
- Overlap_redundancia (% overlap entre audiences)

**REGRAS_OBRIGATORIAS:**
- Detectar targeting muito broad (CPM > [HIPÓTESE: benchmark * 1.3])
- Detectar targeting muito narrow (volume < [HIPÓTESE: 50k])
- Validar lookalike source (conversion vs traffic vs page view)
- Detectar lookalike decay (performance cai > 30% após dia 7)
- Detectar falta de exclusões (retargeting sem excluir conversos)
- Validar cold vs warm ratio (novo vs retargeting)
- Detectar overlap (mesma pessoa em múltiplos segmentos)

**GUARDRAIL:** Segmentação depende de dados de audience size real. Se plataforma não expõe, flag como "dados insuficientes". Não estimar.

---

### **08_meta_ads_specifics_v1.yaml**

**PROPÓSITO:** Diagnosticar issues específicas de Meta Ads (bid strategy, CBO, relevance, placement)

**METRICAS_PRIMARIAS:**
- Relevance_score (1-10)
- Quality_ranking
- Conversion_ranking
- Frequency
- Placement_breakdown (feed, igtv, reels, stories)
- Bid_strategy_efficiency

**REGRAS_OBRIGATORIAS:**
- Verificar Relevance Score < [HIPÓTESE: 6] = creative/targeting weak
- Verificar Quality Ranking < [HIPÓTESE: "GOOD"] = ads low quality
- Detectar frequency > [HIPÓTESE: 2.5] = creative fatigue
- Validar bid strategy vs objetivo (CPC, ROAS, CAC)
- Detectar desempenho por placement (Reels perform diferente)
- Detectar CBO vs ABO (budget consolidation benefit)
- Validar learning phase completado (50 conversões mínimo)

**GUARDRAIL:** Estas métricas são Meta-specific. Se não tiver dados, não forçar. Flag claramente "dados indisponíveis".

---

### **09_google_ads_specifics_v1.yaml**

**PROPÓSITO:** Diagnosticar issues específicas de Google Ads (Quality Score, impression share, search terms)

**METRICAS_PRIMARIAS:**
- Quality_score (1-10)
- Impression_share
- Lost_IS_due_to_rank
- Lost_IS_due_to_budget
- Search_query_performance
- Ad_strength (Google metrics)

**REGRAS_OBRIGATORIAS:**
- Verificar Quality Score < [HIPÓTESE: 6] = landing page ou relevância fraca
- Detectar Lost Impression Share > [HIPÓTESE: 30%] devido a rank/budget
- Validar search terms negativos (muitos irrelevantes = broad keywords)
- Detectar Ad Strength < [HIPÓTESE: "Good"] = ad copy weak
- Validar bid strategy vs objetivo (Target CPA, Target ROAS)
- Detectar budget constrain impact (bid increases needed)
- Validar keyword relevance vs landing page

**GUARDRAIL:** Google Ads tem métricas próprias diferentes de Meta. Não confundir. Flag se dados incompletos.

---

### **10_ga4_gtm_setup_v1.yaml**

**PROPÓSITO:** Validar estrutura de GA4, GTM e qualidade de event tracking

**METRICAS_PRIMARIAS:**
- Event_count (por tipo: ViewContent, Lead, Purchase)
- Event_data_completeness (propriedades presentes)
- Conversion_path_clarity (source → lead → purchase)
- User_property_accuracy
- Discrepancia_platform (GA4 vs Meta vs Google)

**REGRAS_OBRIGATORIAS:**
- Validar eventos padrão nomeados (ViewContent, AddToCart, Purchase, Lead)
- Validar evento Purchase tem: transaction_id, value, currency
- Validar evento Lead tem: lead_value, form_name, lead_category
- Validar UTM parameters preenchidos (source, medium, campaign)
- Validar usuário pode ser rastreado end-to-end (GA4 user journey)
- Detectar eventos duplicados (GTM + native GA4)
- Validar data layer (dataLayer object populated)
- Detectar lag de eventos (> 30min delay)

**GUARDRAIL:** GA4 é complexo. Validar contra documentação oficial. Não assumir setup correto sem auditoria real. Flag warnings vs errors.

---

### **11_VALIDATION_RULES.yaml**

**PROPÓSITO:** Definir padrões de qualidade e guardrails que TODOS os skills devem seguir

```yaml
DOMINIO: "validation"
VERSAO: "1.0"

QUALITY_GATES:
  
  estrutura_obrigatoria:
    - "Toda rule DEVE ter: nome, metrica, threshold, causa_raiz, recomendacao"
    - "Toda rule DEVE ter prazo_teste e metrica_sucesso"
    - "Toda rule DEVE ter confianca (0.0-1.0)"
  
  threshold_validation:
    - "TODO threshold DEVE estar marcado [HIPÓTESE: valor] OU [EVIDÊNCIA: fonte]"
    - "Nenhum threshold pode ser vago (ex: 'alto', 'bom')"
    - "Threshold DEVE ter unidade (%, segundos, ratio, etc)"
  
  causa_raiz_validation:
    - "Causa raiz DEVE ser falsável (pode ser testada)"
    - "Causa raiz NÃO pode ser genérica (ex: 'problem with creative')"
    - "Causa raiz DEVE estar linkada à métrica"
  
  recomendacao_validation:
    - "Recomendação DEVE ser ação concreta (não teoria)"
    - "Recomendação DEVE ter métrica de sucesso associada"
    - "Recomendação DEVE ter prazo de teste"
  
  evitar_absolutamente:
    - "NÃO usar: 'otimizar', 'melhorar', 'aumentar' sem métrica"
    - "NÃO usar adjetivos sem evidência (bom, ruim, excelente)"
    - "NÃO generalizar de 1 caso para todos"
    - "NÃO recomendar sem dados suficientes (flag como 'insuficiente')"
  
  linguagem:
    - "Usar: 'drop-off de 40%' NÃO 'performance baixa'"
    - "Usar: 'bounce_rate > 50% vs baseline 30%' NÃO 'página ruim'"
    - "Usar: 'CVR < 0.5% vs benchmark 2%' NÃO 'conversão fraca'"

CHECKLIST_VALIDAÇÃO_ARQUIVO:
  [ ] Header correto (DOMINIO, VERSAO, DATA, EVOLUIR_POR)
  [ ] DESCRICAO é concisa (max 3 linhas)
  [ ] METRICAS_PRIMARIAS estão bem definidas
  [ ] Cada RULE tem 9 campos obrigatórios
  [ ] Nenhum threshold sem [HIPÓTESE] ou [EVIDÊNCIA]
  [ ] Nenhuma causa raiz genérica
  [ ] Nenhuma recomendação sem métrica de sucesso
  [ ] Confianca é valor 0.0-1.0, justificado
  [ ] Guardrails específicos para o domínio
  [ ] Mínimo 3 exemplos de aplicação real

QUALITY_SCORE:
  100: "Arquivo pronto para produção"
  80-99: "Arquivo bom, minor tweaks"
  60-79: "Arquivo usável, mas requer review"
  <60: "Arquivo rejeitado, refazer"
```

---

## ⚙️ INSTRUÇÕES DE EXECUÇÃO

### PASSO 1: Validação Pré-Geração
Antes de criar cada arquivo, verificar:
- [ ] Arquivo não é duplicado (check contra auditoria_v1 já existente)
- [ ] Domínio é claro e único
- [ ] Há suficiente expertise para 5+ rules robustas

### PASSO 2: Geração
Para cada arquivo (02-10):
1. Copiar ESTRUTURA_OBRIGATORIA acima
2. Preencher campos específicos do arquivo
3. Criar mínimo 5 rules, máximo 10
4. Validar contra GUARDRAILS
5. Gerar 2-3 exemplos de aplicação real

### PASSO 3: Validação Pós-Geração
Para cada arquivo gerado:
1. Executar CHECKLIST_VALIDAÇÃO_ARQUIVO
2. Calcular QUALITY_SCORE
3. Flag se < 80, ajustar
4. Salvar com naming: `NN_dominio_vX.yaml`

### PASSO 4: Output Final
Criar arquivo de sumário:
```
SUMÁRIO_GERAÇÃO_SKILLS.txt
├─ Data: 2024-08-02
├─ Arquivos gerados: 10
├─ Règles totais: ~60-70
├─ Quality score médio: X.X
├─ Alerts: [lista de warnings]
└─ Ready for: Integração em agente
```

---

## 🎯 CRITÉRIOS DE SUCESSO

**Arquivo considerado "pronto" quando:**

✅ **Estrutura**
- [ ] Header completo e correto
- [ ] Descrição concisa (não vaga)
- [ ] 5-10 rules bem definidas

✅ **Qualidade**
- [ ] Cada threshold tem [HIPÓTESE]
- [ ] Cada causa raiz é falsável
- [ ] Cada recomendação tem métrica_sucesso
- [ ] Nenhuma genericidade

✅ **Aplicabilidade**
- [ ] Funciona para QUALQUER cliente (não específico)
- [ ] Funciona para QUALQUER vertical (adaptável)
- [ ] Exemplos demonstram uso real
- [ ] Guardrails previnem misuso

✅ **Evoluibilidade**
- [ ] Campo ADHOC pronto (ADHOC-DOMINIO-001, etc)
- [ ] Histórico de evolução documentado
- [ ] Confiança justificada

---

## 🚨 RED FLAGS (Rejeitar arquivo se houver)

❌ Threshold sem [HIPÓTESE]
❌ Causa raiz genérica (ex: "creative is weak")
❌ Recomendação sem métrica de sucesso
❌ Adjetivos não-mensuráveis (ex: "bom", "ótimo")
❌ Regras que se contradizem
❌ Exemplos que não aplicam na prática
❌ Guardrails que não protegem contra misuso
❌ Arquivo tão genérico que serve para tudo (útil para nada)

---

## 📊 TEMPLATE SUMMARY OUTPUT

Ao final, gerar este arquivo:

```yaml
GENERATION_SUMMARY:
  timestamp: "2024-08-02T{time}"
  total_files: 10
  total_rules: 67
  
  files_status:
    01_auditoria_v1.yaml: "SKIPPED (já existe)"
    02_funil_diagnostico_v1.yaml: "✅ GENERATED | Quality: 92/100"
    03_landing_page_cro_v1.yaml: "✅ GENERATED | Quality: 88/100"
    04_tracking_mensuração_v1.yaml: "✅ GENERATED | Quality: 85/100"
    05_criativos_copy_v1.yaml: "✅ GENERATED | Quality: 90/100"
    06_oferta_proposta_valor_v1.yaml: "✅ GENERATED | Quality: 83/100"
    07_segmentacao_publicos_v1.yaml: "✅ GENERATED | Quality: 86/100"
    08_meta_ads_specifics_v1.yaml: "✅ GENERATED | Quality: 91/100"
    09_google_ads_specifics_v1.yaml: "✅ GENERATED | Quality: 89/100"
    10_ga4_gtm_setup_v1.yaml: "✅ GENERATED | Quality: 87/100"
    11_VALIDATION_RULES.yaml: "✅ GENERATED | Quality: 95/100"
  
  average_quality: 88.6/100
  
  alerts:
    - "File 06 (oferta): Algumas regras podem precisar validação business"
    - "File 07 (segmentacao): Recomenda dados de audience size real"
  
  next_steps:
    - "Arquivos salvos em: /mnt/user-data/outputs/checklists/"
    - "Integrar em agente diagnostico"
    - "Testar com cliente piloto"
    - "Coletar feedback e evolve para v1.1"
  
  ready_for_production: true
```

---

## 🎓 EXEMPLO DE UMA BOA RULE

```yaml
rule_001:
  nome: "headline_mismatch_anuncio_lp"
  metrica: "headline_match_score (0-100)"
  threshold: "[HIPÓTESE: score < 70]"
  alerta: "Quando score < 70 (headline LP ≠ headline anúncio)"
  
  causa_raiz_provavel: |
    Quando usuário clica em anúncio com 'Economize 50% HOJE',
    mas chega em LP com 'Descubra Nossas Ofertas',
    há desconexão de contexto que causa bounce (evidência: bounce_rate +40%)
  
  recomendacao: |
    Modificar headline LP para ser IDÊNTICO ao headline do anúncio.
    Exemplo: Anúncio tem "Camiseta Premium R$29,90" → LP deve ter EXATAMENTE isso acima do fold.
  
  prazo_teste: "7 dias (mínimo 50 cliques)"
  
  metrica_sucesso: |
    Sucesso = bounce_rate LP cai 30%+ E/OU form_start sobe 25%+
    Fracasso = mudança < 10% (causa raiz pode ser outra)
  
  evoluiu_por: "ADHOC-LP-001 (v1 era genérico, v2 específico com exemplos)"
  
  confianca: 0.92
  justificativa_confianca: |
    - Testado em 15+ campanhas ecommerce
    - Resultados: 12 melhoria (80%), 3 sem mudança (20%)
    - Efeito tamanho: +35% conversão média
    - Aplicável em qualquer vertical com messaging-sensitive audience
```

---

**Pronto para gerar? Executar seguindo estrutura acima com máximo rigor. 🚀**
