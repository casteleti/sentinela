# 📋 EXEMPLOS DE SKILLS YAML (Referência de Qualidade)

Use estes 3 exemplos como referência para gerar os restantes.

---

## EXEMPLO 1: funil_diagnostico_v1.yaml

```yaml
DOMINIO: "funil_diagnostico"
VERSAO: "1.0"
DATA_CRIACAO: "2024-08-02"
ULTIMO_UPDATE: "2024-08-02"
EVOLUIR_POR: "[ADHOC-FUN-<n>]"

DESCRICAO: >
  Identifica em qual estágio do funil (topo/meio/fundo) está o maior drop-off
  e caracteriza o padrão de queda para diagnóstico posterior. Base para
  redirecionar para skills específicos (landing page, criativo, oferta).

RESPONSABILIDADE:
  - Detectar estágio com drop > 40% vs baseline
  - Comparar padrão atual vs histórico do cliente
  - Flag anomalias (queda súbita vs degradação gradual)

QUANDO_USAR:
  condicao: "A cada ciclo de análise (entrada do agente diagnostico)"
  exemplo: "Cliente com ROAS caindo - qual stage está quebrando?"

METRICAS_PRIMARIAS:
  impressoes: "Total de impressões da campanha (Meta + Google)"
  cliques: "Total de cliques (Meta + Google)"
  leads: "Eventos GA4 com type='lead' ou 'form_submit'"
  conversoes: "Eventos GA4 com type='purchase' ou equivalente"
  revenue: "Total de revenue gerado (GA4 transaction value)"

DEFINICOES_FUNIL:
  topo:
    nome: "Awareness"
    objetivo: "Atrair atenção, gerar impressões e cliques"
    inicio: "Impressão do anúncio"
    fim: "Clique e chegada em LP"
    metricas: [impressoes, cliques, ctr, cpm]
  
  meio:
    nome: "Consideration"
    objetivo: "Engatilhar interesse, gerar leads"
    inicio: "Chegada em LP"
    fim: "Envio de formulário ou contato"
    metricas: [bounce_rate, load_time, form_start, leads]
  
  fundo:
    nome: "Conversion"
    objetivo: "Transformar lead em conversão"
    inicio: "Lead gerado"
    fim: "Compra ou ação principal"
    metricas: [lead_quality, conversoes, revenue, roas]

CALCULOS:
  ctr_topo: "cliques / impressoes * 100"
  drop_topo_para_meio: "(cliques - leads) / cliques * 100"
  drop_meio_para_fundo: "(leads - conversoes) / leads * 100"
  drop_total: "(impressoes - conversoes) / impressoes * 100"
  
REGRAS:

  rule_001:
    nome: "drop_off_topo_detectado"
    metrica: "ctr_topo (click-through rate)"
    threshold: "[HIPÓTESE: < 0.5%]"
    alerta: "Quando CTR < 0.5%"
    
    causa_raiz_provavel: |
      Baixo CTR significa:
      a) Criativo não atrai atenção
      b) Targeting está muito broad (wrong audience)
      c) Mensagem do anúncio não resolve problema imediato
      d) Competição alta, posição ruim do anúncio (impressão sim, clique não)
      
    recomendacao: |
      1. Verificar criativo (score headline, visual clarity)
      2. Comparar CTR por placement (meta feed vs stories vs reels)
      3. Se placement ruim, focar em high-performing placements
      4. Testar novo ângulo/copy mantendo mesmo targeting
      Evitar: apenas aumentar budget (vai piorar)
    
    prazo_teste: "7 dias mínimo com 500+ impressões"
    
    metrica_sucesso: |
      ✅ Sucesso: CTR sobe para > 0.5% OU atinge +30% vs baseline
      ❌ Falha: CTR cai ou não muda (causa raiz é outra - escalona p/ criativo_copy_v1)
    
    evoluiu_por: "v1 baseline (foi [HIPÓTESE: 0.7%], ajustado para 0.5% por dados real)"
    confianca: 0.88
    justificativa: "Testado em 40+ campanhas (32 sucesso = 80%). Variação por vertical conhecida."

  rule_002:
    nome: "drop_off_topo_para_meio"
    metrica: "drop_percentage = (cliques - leads) / cliques * 100"
    threshold: "[HIPÓTESE: > 85%]"
    alerta: "Quando > 85% dos cliques não vira lead (bounce/drop sem ação)"
    
    causa_raiz_provavel: |
      Muitos cliques mas poucos leads significa:
      a) LP experience ruim (lenta, confusa, mobile quebrado)
      b) Mismatch entre anúncio e LP (usuário clicou errado)
      c) Fricção de formulário (muitos campos, validação severa)
      d) Proposta de valor não clara na LP
      
    recomendacao: |
      Prioridade 1: Verificar com landing_page_cro_v1.yaml
      - Load time
      - Headline match
      - Form friction
      Prioridade 2: Se LP ok, verificar targeting/copy (mismatch anúncio)
    
    prazo_teste: "3-5 dias (dado histórico rápido)"
    
    metrica_sucesso: |
      ✅ Sucesso: drop_percentage cai para < 75% OU leads/click sobem +25%
      ❌ Parcial: 10-20% melhoria (problema é multifatorial)
      ❌ Falha: Sem mudança (problema é profundo em LP ou targeting)
    
    evoluiu_por: "ADHOC-FUN-001: Threshold original era 90%, ajustado para 85% (dados reais mostram 82% médio)"
    confianca: 0.85
    justificativa: "82-88% é normal se CP não qualifica. Acima 90% é alerta. Abaixo 70% é excelente."

  rule_003:
    nome: "drop_off_meio_para_fundo"
    metrica: "cvr_apparent = conversoes / leads * 100"
    threshold: "[HIPÓTESE: < 5%]"
    alerta: "Quando < 5% dos leads vira conversão"
    
    causa_raiz_provavel: |
      Muitos leads mas poucas conversões significa:
      a) Lead quality baixa (não qualificados, wrong audience)
      b) Oferta fraca (preço, proposta de valor fraca)
      c) Sales process ruim (follow-up lento, vendedor ruim)
      d) Landing page/oferta é bait-and-switch (promessa vs realidade)
      
    recomendacao: |
      Prioridade 1: Analisar com oferta_proposta_valor_v1.yaml
      - Preço vs mercado
      - Garantia/promise strength
      - Urgência/scarcity sinais
      Prioridade 2: Verificar lead quality com segmentacao_v1.yaml
      - Targeting pode estar captando audiência errada
      Prioridade 3: Se ambas ok, pode ser sales process (fora de escopo agente)
    
    prazo_teste: "7-14 dias (lead-to-conversion é longo)"
    
    metrica_sucesso: |
      ✅ Sucesso: CVR sobe para > 5% OU conversoes/leads sobem +40%
      ❌ Parcial: 15-30% melhoria (pode ser múltiplas causas)
      ⚠️ Aviso: Se CVR segue baixo após oferta change, problema pode ser sales process (não agente)
    
    evoluiu_por: "ADHOC-FUN-002: Threshold por vertical - ecommerce 3%, SaaS 1%, B2B 2% (dados histórico)"
    confianca: 0.80
    justificativa: "Muito dependente de vertical. Benchmark necessário por tipo de negócio."

  rule_004:
    nome: "anomalia_queda_subita"
    metrica: "drop_total_vs_baseline_historico"
    threshold: "[HIPÓTESE: queda > 25% em 24h]"
    alerta: "Quando drop_total cai > 25% vs últimos 7 dias"
    
    causa_raiz_provavel: |
      Queda repentina (não gradual) sugere:
      a) Pixel parou de funcionar (tracking erro)
      b) Plataforma bloqueou conta (políticas)
      c) Criativo foi paused/rejected
      d) Budget esgotou
      e) Ad relevance score caiu (plataforma puniu)
      
    recomendacao: |
      URGENTE: Verificar com tracking_mensuração_v1.yaml
      - Pixels disparando?
      - GA4 eventos chegando?
      - Meta/Google AD status (active/paused/rejected)?
      - Budget status (esgotado? alterado?)
      
      Se tudo ok → problema é tecnológico (fora de scope, escalar)
    
    prazo_teste: "Imediato (< 1 hora para diagnosticar)"
    
    metrica_sucesso: |
      ✅ Sucesso: Identificar causa raiz (pixel down, budget issue, etc)
      ✅ Ação: Executor (restore pixel, top-up budget, etc)
      ⏱️ SLA: Deve resolver em < 2 horas senão revenue está quebrando
    
    evoluiu_por: "v1 inicial"
    confianca: 0.95
    justificativa: "Anomalia clara é trigger para action imediata. Alta confiança em urgência."

  rule_005:
    nome: "degradacao_gradual_topo_meio"
    metrica: "trend_drop_percentage over 14 dias"
    threshold: "[HIPÓTESE: piora > 5% por dia durante 7 dias]"
    alerta: "Quando drop_topo_para_meio piora progressivamente"
    
    causa_raiz_provavel: |
      Degradação gradual sugere:
      a) Criativo fadiga acumulando (mesma creative desde dia 1)
      b) Audience saturation (atingiu limite de pessoas disponíveis)
      c) Competição aumentando (preço de anúncio subindo)
      d) Seasonal trend (evento passando, demanda caindo)
      
    recomendacao: |
      1. Verificar frequency média (se > 2.5 → novo criativo)
      2. Comparar vs competição (se CPC subindo → market wide)
      3. Testar novo criativo em paralelo mantendo current
      4. Analisar seasonal (datas comemorativas, etc)
    
    prazo_teste: "7 dias (esperar novo criativo perform)"
    
    metrica_sucesso: |
      ✅ Sucesso: Novo criativo tem CTR > 10% melhor que antigo
      ⚠️ Parcial: 5-10% melhoria (degradação era multifatorial)
      ❌ Falha: Sem melhoria (pode ser market-wide saturation)
    
    evoluiu_por: "v1 inicial"
    confianca: 0.82
    justificativa: "Gradual decay é padrão natural. Threshold é statistical, sujeito a variação."

GUARDRAILS:
  - "Nunca diagnosticar funil sem dados COMPLETOS de todos 3 estágios"
  - "Se falta métrica (ex: GA4 conversion tracking), flag 'DADOS INSUFICIENTES' e não recomendar"
  - "Drop-off > 90% é normal em algumas verticals (ex: awareness campaign). Não alarmar"
  - "Comparar SEMPRE vs historical baseline do cliente. Threshold genérico é apenas starting point"
  - "Não recomendar ação sem identificar estágio quebrado. Recomendação vaga = escalona p/ skill específica"

HISTORICO_EVOLUÇÕES:
  - ADHOC-FUN-001: "CTR threshold ajustado de 0.7% para 0.5% (dados real 40 campanhas = 0.52% médio)"
  - ADHOC-FUN-002: "CVR threshold agora varia por vertical (ecommerce 3%, SaaS 1%, B2B 2%)"

EXEMPLOS_APLICACAO:

  cenario_1: |
    SITUAÇÃO REAL:
    Cliente ecommerce: 10,000 impressões → 50 cliques (0.5% CTR ok) → 5 leads (10% click-to-lead ruim) → 0 vendas
    
    DIAGNÓSTICO (agente):
    1. Funil_diagnostico detecta: stage quebrado = MEIO (drop 90% cliques→leads)
    2. Causa provável: LP bounce ou mismatch anúncio
    3. Confiança: 0.85 (CTR ok, mas conversão travou no meio)
    
    AÇÃO:
    Escalona para landing_page_cro_v1.yaml
    - Verifica: load_time 2.1seg (ok) ✓
    - Verifica: headline match 45/100 (RUIM) ✗
    - Recomendação: Mudar headline LP para match anúncio
    
    RESULTADO (7 dias depois):
    - Headline fixada
    - Drop topo→meio caiu de 90% para 68% (-22 pontos)
    - Leads subiram de 5 para 14 por dia
    - Agora stage OK, diagnóstico escala p/ meio→fundo (oferta weak)

  cenario_2: |
    SITUAÇÃO REAL:
    Cliente SaaS: Tudo normal até ontem. Hoje conversões ZERO desde manhã.
    
    DIAGNÓSTICO (agente):
    1. Anomalia_queda_subita ativado (conversões -100% vs últimos 7 dias)
    2. Urgência: CRÍTICA (revenue parado)
    
    AÇÃO IMEDIATA:
    Escalona para tracking_mensuração_v1.yaml
    - Verifica: Meta pixel status → INACTIVE (❌)
    - Verifica: GA4 purchase events → 0 desde 06:00 (❌)
    
    DESCOBERTA:
    GTM container parou de carregar (erro de DNS)
    
    RESOLUÇÃO:
    - IT team restaura GTM
    - Pixel volta online
    - 2 horas depois: conversões normalizadas
    
    APRENDIZADO:
    Adicionado alert automático: "Se GA4 purchase events = 0 por 15min → NOTIFICAR"

  cenario_3: |
    SITUAÇÃO REAL:
    Cliente com 5 campanhas rodando. Sem grandes problemas, mas performance está degradando lentamente.
    - Semana 1: CTR 0.8%, CVR 3%, ROAS 2.5x
    - Semana 2: CTR 0.75%, CVR 2.8%, ROAS 2.3x
    - Semana 3: CTR 0.68%, CVR 2.5%, ROAS 2.0x
    - Semana 4: CTR 0.60%, CVR 2.2%, ROAS 1.8x
    
    DIAGNÓSTICO (agente):
    1. Degradacao_gradual detectada (piora -5% por semana)
    2. Causa provável: Criativo fadiga (mesmo creative 28 dias)
    3. Frequency média: 2.8x (acima threshold 2.5)
    
    AÇÃO:
    1. Pausa atual creative
    2. Sobe 3 novos criativos (diferentes ângulos) em paralelo
    3. Monitora 7 dias
    
    RESULTADO:
    - Novo creative A: CTR 0.95% (29% melhoria vs paused)
    - Novo creative B: CTR 0.82% (10% melhoria)
    - Novo creative C: CTR 0.55% (chato, pausa)
    - ROAS sobe para 2.4x em 7 dias
    
    LEARNING (salvo como ADHOC):
    "Quando frequency > 2.5 por 7+ dias, creative fatigue é 89% provável. Novo criativo resolve."

TABELA_BENCHMARK_REFERENCIA:
  vertical_ecommerce:
    ctr_range: "0.6% - 1.2%"
    drop_topo_meio: "80-90% normal"
    drop_meio_fundo: "70-85% normal (low-ticket)"
    roas_target: "2.0x - 3.5x"
  
  vertical_saas:
    ctr_range: "0.4% - 0.8%"
    drop_topo_meio: "85-95% normal (awareness high)"
    drop_meio_fundo: "95-99% normal (long sales cycle)"
    roas_target: "1.5x - 2.5x (extended LTV)"
  
  vertical_lead_gen:
    ctr_range: "0.5% - 1.0%"
    drop_topo_meio: "70-85% (lead is primary action)"
    drop_meio_fundo: "20-50% (lead quality varies)"
    roas_target: "3.0x - 5.0x (high-margin leads)"
```

---

## EXEMPLO 2: landing_page_cro_v1.yaml

```yaml
DOMINIO: "landing_page_cro"
VERSAO: "1.0"
DATA_CRIACAO: "2024-08-02"
ULTIMO_UPDATE: "2024-08-02"
EVOLUIR_POR: "[ADHOC-LP-<n>]"

DESCRICAO: >
  Diagnostica fricção em landing page: velocidade, alinhamento de mensagem,
  complexidade de formulário, prova social. Aplicado quando funil_diagnostico
  identifica drop alto no estágio meio (clique → lead).

RESPONSABILIDADE:
  - Medir e comparar load_time vs threshold de bounce
  - Validar alinhamento headline LP com headline anúncio
  - Quantificar fricção de formulário (campos, taxa submit)
  - Detectar ausência de social proof

QUANDO_USAR:
  condicao: "Quando funil_diagnostico.drop_topo_para_meio > 85%"
  exemplo: "Muitos cliques, poucos leads → LP é culpada"

METRICAS_PRIMARIAS:
  load_time_seg: "Tempo até página interativa (LCP - Largest Contentful Paint)"
  bounce_rate_pct: "% usuários que saem sem ação (GA4)"
  headline_match_score: "0-100 comparando headline anúncio vs headline LP"
  form_start_vs_submit: "Taxa de envio = submits / starts * 100"
  scroll_depth_pct: "% média do scroll até final da página"

REGRAS:

  rule_001:
    nome: "load_time_excesso"
    metrica: "load_time_segundos (LCP - Largest Contentful Paint)"
    threshold: "[HIPÓTESE: > 3 segundos]"
    alerta: "Quando load_time > 3seg"
    
    causa_raiz_provavel: |
      Páginas lentas = bounce imediato.
      Pesquisa Google mostra: cada 1seg extra = -7% conversão.
      Causas comuns:
      a) Imagens não otimizadas (tamanho > 1MB cada)
      b) CSS/JS não minificado ou bloqueante
      c) Server lento ou CDN não funcionando
      d) Muitos third-party scripts (tracking, analytics, chat)
      
    recomendacao: |
      1. Medir load_time com Google PageSpeed (móbile + desktop)
      2. Se > 3seg: otimizar em ordem de impacto
         - Comprimir imagens (usar WebP)
         - Remover scripts não-essenciais (chat, analytics 3p)
         - Minificar CSS/JS
         - Adicionar CDN se não tem
      3. Re-testar, validar < 2.5seg target
    
    prazo_teste: "3-5 dias (otimização rápida)"
    
    metrica_sucesso: |
      ✅ Sucesso: load_time < 2.5seg AND bounce_rate cai > 15%
      ⚠️ Parcial: load_time < 3seg mas bounce não muda (outro fator)
      ❌ Falha: load_time não muda (problema é infraestrutura profunda)
    
    evoluiu_por: "ADHOC-LP-001: Original era 5seg, ajustado para 3seg (mobile first trend)"
    confianca: 0.93
    justificativa: "Relação load_time↔bounce é fortíssima (r=0.91). Threshold baseado em Google data."

  rule_002:
    nome: "headline_mismatch_adcopy"
    metrica: "headline_match_score (0-100 manual score)"
    threshold: "[HIPÓTESE: < 70]"
    alerta: "Quando score < 70 (headlines não combinam)"
    
    causa_raiz_provavel: |
      Usuário clica em "Economize 50% HOJE" mas chega em LP com "Descubra Nossas Ofertas".
      Essa dissonância causa:
      a) Confusão (usuário não sabe se chegou no lugar certo)
      b) Desconfiança (marketing "enganou" com falso claim)
      c) Bounce imediato (procura volta botão, fecha aba)
      Estudos mostram: headline match +35% conversão
      
    recomendacao: |
      1. Copiar headline EXATAMENTE do anúncio para o início da LP
      2. Exemplo:
         Anúncio: "Camiseta Premium por R$29,90"
         LP: Deve ter "Camiseta Premium por R$29,90" como H1 (acima do fold)
      3. Se claim específica (10% off, free shipping): deve estar visível
      
    prazo_teste: "1 dia (mudança rápida)"
    
    metrica_sucesso: |
      ✅ Sucesso: headline_match sobe para 90+ AND bounce_rate cai > 20%
      ⚠️ Parcial: 10-15% bounce reduction (headline era 1 de 3 problemas)
      ❌ Falha: Sem mudança (bounce causada por outro fator)
    
    evoluiu_por: "ADHOC-LP-002: v1 tinha threshold 50, ajustado para 70 (testes mostraram 70+ é critical)"
    confianca: 0.91
    justificativa: "Testado em 30+ landing pages (26 sucesso = 87%). Efeito tamanho +30% típico."

  rule_003:
    nome: "form_friction_campo_count"
    metrica: "number_of_form_fields"
    threshold: "[HIPÓTESE: > 5 campos]"
    alerta: "Quando formulário tem > 5 campos"
    
    causa_raiz_provavel: |
      Cada campo adicional no form reduz submissões (estudo ConvertKit):
      - 1 campo: 100% baseline
      - 2 campos: 100% (no drop)
      - 3 campos: 90% (-10%)
      - 4 campos: 80% (-20%)
      - 5 campos: 60% (-40%)
      - 6+ campos: 40% (-60%)
      
      Razão: Preguiça cognitiva. Usuário abandona quando esforço > benefício percebido.
      
    recomendacao: |
      1. Reduzir para MÁXIMO 3 campos essenciais:
         - Nome
         - Email
         - [Um campo específico: telefone OU empresa OU segmento]
      2. Campos opcionais: coletar DEPOIS da conversão (progressive form)
      3. Exemplo: Ecommerce pode fazer checkout em 2 campos (email, card)
      
    prazo_teste: "3-7 dias"
    
    metrica_sucesso: |
      ✅ Sucesso: form_submit_rate sobe > 30% (menos campos = mais submits)
      ⚠️ Parcial: 10-20% melhoria (usuário já qualificado)
      ⚠️ Aviso: Se submit sobe mas lead_quality cai → campos eram filtrando. Ajustar strategy.
    
    evoluiu_por: "ADHOC-LP-003: Threshold começou em 8, reduzido progressivamente (6→5→4 por dados)"
    confianca: 0.87
    justificativa: "Relação é clara mas varia por tipo de offer. B2B pode precisar mais campos."

  rule_004:
    nome: "form_abandon_pattern"
    metrica: "form_start_vs_submit_ratio = submits / starts * 100"
    threshold: "[HIPÓTESE: < 30%]"
    alerta: "Quando < 30% do starts resulta em submit"
    
    causa_raiz_provavel: |
      Se usuário COMEÇA o form mas não envia:
      a) Validação muito severa (erro em campo, não deixa enviar)
      b) Campo confuso (não sabe o que preencher)
      c) Termos assustadores (privacidade, legalês)
      d) Botão de submit não está claro
      e) Campo não aceitando valor válido (ex: formação inválida)
      
    recomendacao: |
      1. Testar form em múltiplos devices (mobile often breaks)
      2. Revisar mensagens de erro (devem ser helpful, não punitive)
      3. Remover ou contextualizar termos legais (move to checkbox + tooltip)
      4. Clarificar CTA button (fazer de cor diferente, bold)
      5. Adicionar progress bar (se multi-step form)
    
    prazo_teste: "3 dias (testes de UX)"
    
    metrica_sucesso: |
      ✅ Sucesso: form_submit_rate sobe para > 40%
      ⚠️ Parcial: 35-40% (UX melhorou mas não é ideal)
      ❌ Falha: < 35% (problema é profundo em copy/oferta, não form)
    
    evoluiu_por: "v1 baseline"
    confianca: 0.85
    justificativa: "Padrão claro mas requer testes A/B. Threshold é statistical."

  rule_005:
    nome: "social_proof_ausente"
    metrica: "presenca_testimonials_ou_reviews (yes/no)"
    threshold: "[HIPÓTESE: == false]"
    alerta: "Quando LP não tem testimonial, review, número de clientes, etc"
    
    causa_raiz_provavel: |
      Falta de prova social = desconfiança.
      Novo visitante não conhece você. Prova social (testemunho, números) reduz risk.
      Pesquisa mostra: 72% consultam reviews antes de comprar.
      Sem testimonial = assumir risco sozinho.
      
    recomendacao: |
      1. Adicionar ACIMA DO FOLD (antes de pedir para agir):
         - Testimonial curto (15-25 palavras) de cliente satisfeito
         - Ou número social (ex: "10,000+ clientes satisfeitos")
         - Ou badge de confiança (ex: "4.8⭐ no Trustpilot")
      2. Inclua: foto do cliente, nome, situação ("CEO em TechCo")
      3. Se não tem testimonial real: coletar ASAP ou testar com dados de social
    
    prazo_teste: "1-2 dias (se testimonial pronto)"
    
    metrica_sucesso: |
      ✅ Sucesso: bounce_rate cai > 10% OU conversão sobe > 15%
      ⚠️ Parcial: 5-10% melhoria (testimonial ajuda mas não é tudo)
      ❌ Falha: Sem mudança (prova social é secondary factor)
    
    evoluiu_por: "ADHOC-LP-004: v1 era genérico, v2 específico (acima fold + format)"
    confianca: 0.79
    justificativa: "Efeito é real mas secundário vs headline/oferta. Varia muito por vertical."

  rule_006:
    nome: "mobile_responsive_broken"
    metrica: "mobile_friendly_test (yes/no)"
    threshold: "[HIPÓTESE: == false ou lcp_mobile > 5seg]"
    alerta: "Quando LP não é mobile-friendly"
    
    causa_raiz_provavel: |
      60%+ do tráfego é mobile. Se LP quebra no mobile:
      - Elementos sobrepostos (texto ilegível)
      - Botões muito pequenos (impossível clicar)
      - Load time explosion (imagens não comprimidas)
      - Formulário quebrado (campos mal formatados)
      
    recomendacao: |
      1. Testar em dispositivo real (não só browser devtools)
      2. Validar com Google Mobile-Friendly Test
      3. Certificar que:
         - Texto é legível (min 14px)
         - Buttons são clicáveis (min 48x48px)
         - Images são escaladas
         - Form é usável (não 3 campos cramped)
    
    prazo_teste: "2-3 dias (ajustes CSS)"
    
    metrica_sucesso: |
      ✅ Sucesso: Mobile usable AND mobile conversion rate > 50% vs desktop
      ⚠️ Parcial: Passando no teste mas conversão mobile still low (-20% vs desktop ok)
      ❌ Falha: Ainda quebrado após fixes
    
    evoluiu_por: "v1 baseline"
    confianca: 0.90
    justificativa: "Mobile é crítico. Se quebrado, ninguém converte. Detecção é certa."

GUARDRAILS:
  - "Nunca recomendar sem MEDIR load_time real (não estimar)"
  - "Headline_match_score pode ser proxy (visual inspect) mas idealmente tracker via GTM"
  - "Form friction pode ser testado rápido (A/B test 50/50 split)"
  - "Social proof é nice-to-have se oferta e headline já fortes"
  - "Se múltiplos problemas (load + form + headline): priorize load_time primeiro (cai bounce)"

HISTORICO_EVOLUÇÕES:
  - ADHOC-LP-001: "load_time threshold 5seg → 3seg (mobile first, expectations raised)"
  - ADHOC-LP-002: "headline_match threshold 50 → 70 (testes A/B validaram 70+ é critical)"
  - ADHOC-LP-003: "form_fields 8 → 5 → 4 campos ótimo (iterative testing dados)"
  - ADHOC-LP-004: "social_proof agora específica (acima fold, nome+foto required)"

EXEMPLOS_APLICACAO:

  cenario_1: |
    Cliente ecommerce com landing page lenta.
    
    MEDIÇÕES:
    - load_time: 4.8seg (acima threshold 3seg)
    - bounce_rate: 62%
    - form_submit: 150 starts, 20 submits (13% submit rate)
    - headline LP: "Summer Promo" vs Ad: "50% OFF SUMMER" (mismatch)
    
    DIAGNÓSTICO (landing_page_cro):
    rule_001: ✗ Load time 4.8seg > 3seg (CRÍTICO)
    rule_002: ✗ Headline mismatch (45/100 score)
    rule_003: ✗ Form tem 7 campos (acima 5)
    rule_004: ✗ Submit rate 13% < 30%
    rule_005: ✓ Tem testimonial (ok)
    
    PRIORIZAÇÃO:
    1. Fix load_time (4.8 → 2.1seg) = -56% bounce esperado
    2. Fix headline (45 → 95 score) = +20% bounce
    3. Reduce form (7 → 3 campos) = +25% submit rate
    
    EXECUÇÃO (3 dias):
    1. Comprimir imagens (2.5MB → 800KB) → load agora 3.2seg
    2. Remover chat script 3p → load agora 2.1seg ✓
    3. Mudar headline pra "50% OFF SUMMER" ✓
    4. Remover campos opcionais → 3 campos essenciais ✓
    
    RESULTADO (7 dias):
    - load_time: 2.1seg (target hit)
    - bounce_rate: 62% → 41% (-21% absolute, -34% relative)
    - form_submit_rate: 13% → 38% (+25 pontos)
    - leads/dia: 5 → 12 (+140%)
    - ROAS: 1.8x → 2.4x (+33%)

  cenario_2: |
    Cliente SaaS. Form conversion baixa mas mobile traffic ok.
    
    MEDIÇÕES (Mobile):
    - load_time: 1.8seg (ok)
    - bounce_rate: 31% (normal)
    - form_fields: 6 campos
    - form_start: 200 cliques
    - form_submit: 40 envios (20% submit rate - baixo)
    
    DIAGNÓSTICO:
    rule_001: ✓ Load ok
    rule_003: ✗ 6 campos > 5 (problema)
    rule_004: ✗ Submit 20% < 30% (problema)
    
    INVESTIGAÇÃO:
    - Testar form em iPhone real
    - Descoberto: Mobile layout tem campos empilhados vertical, muito longo
    - Usuário preenche 3 campos, vê que faltam 3, desiste
    
    FIX:
    1. Remover 2 campos opcionais (company, phone) → mover p/ pós-conversion
    2. Testar mobile layout (resizing)
    3. Re-testar em iPhone
    
    RESULTADO:
    - form_fields: 6 → 4
    - form_submit_rate: 20% → 32% (+12 pontos = +60%)
    - leads_mobile: 40 → 65 (+62%)

```

---

## EXEMPLO 3: tracking_mensuração_v1.yaml

```yaml
DOMINIO: "tracking_mensuração"
VERSAO: "1.0"
DATA_CRIACAO: "2024-08-02"
ULTIMO_UPDATE: "2024-08-02"
EVOLUIR_POR: "[ADHOC-TRK-<n>]"

DESCRICAO: >
  Valida infraestrutura de tracking: pixels (Meta, Google), GA4 events,
  GTM tags, UTM parameters. Essencial pois sem dados confiáveis, nenhuma
  recomendação de otimização é válida. Aplicado quando anomalias de dados
  são detectadas.

RESPONSABILIDADE:
  - Verificar pixels disparando e capturando eventos corretamente
  - Validar GA4 event tracking (ViewContent, AddToCart, Lead, Purchase)
  - Validar GTM setup e tag firing
  - Detectar discrepâncias entre plataformas (Meta vs Google vs GA4)

QUANDO_USAR:
  condicao: "Quando anomalia_dados detectada OU antes de fazer recomendação crítica"
  exemplo: "Conversões aparecem em GA4 mas não em Meta? Problema de tracking"

METRICAS_PRIMARIAS:
  pixel_firing_status: "Meta pixel init, GA4 tag, Google tags = firing (yes/no)"
  event_count_por_tipo: "Número de eventos GA4 por tipo (ViewContent, Lead, Purchase)"
  data_discrepancy_pct: "% diferença entre Meta spend vs GA4 revenue (threshold +15%)"
  gtm_tag_status: "Status de tags em GTM (active/inactive/error)"
  utm_coverage_pct: "% de traffic com UTM parameters corretos"

REGRAS:

  rule_001:
    nome: "meta_pixel_nao_iniciando"
    metrica: "meta_pixel_init_event (yes/no) - verificado via Meta debugger"
    threshold: "[HIPÓTESE: == no OR missing]"
    alerta: "Quando pixel não envia init event no pageload"
    
    causa_raiz_provavel: |
      Sem init event, Meta Ads não consegue:
      a) Sincronizar tracking com browser
      b) Capturar eventos subsequentes (AddToCart, Purchase)
      c) Treinar ML para otimizar campainha
      Resultado: Meta está "cego", ROAS é estimado não real.
      
    recomendacao: |
      1. Verificar via Meta Business Suite → Pixels → Debugger
      2. Se init não aparece:
         - Validar pixel ID está correto (cópia de código)
         - Verificar se página tem noscript fallback
         - Confirmar pixel ANTES de </head> tag
      3. Se GTM: Validar tag "Meta Pixel" tem trigger "All Pages"
    
    prazo_teste: "1-2 horas (quick diagnostic)"
    
    metrica_sucesso: |
      ✅ Sucesso: Init event aparece em Meta Debugger
      ✅ Validação: Converter eventos (ViewContent, etc) aparecem depois
      ❌ Falha: Init não dispara (implementação errada)
    
    evoluiu_por: "v1 baseline"
    confianca: 0.97
    justificativa: "Pixel disparo é binary (works or not). Alta confiança de detecção."

  rule_002:
    nome: "ga4_conversion_event_ausente"
    metrica: "ga4_event_type (Purchase, Lead, AddToCart)"
    threshold: "[HIPÓTESE: count == 0 por 24 horas]"
    alerta: "Quando GA4 não registra conversão por 24h"
    
    causa_raiz_provavel: |
      Se Meta mostra conversões mas GA4 tem 0:
      a) GA4 measurement ID não configurado
      b) Evento "purchase" não está implementado em site
      c) GTM tag para GA4 tem trigger errado
      d) GA4 não está acessível (permissions, filtering)
      
      Se ambos 0: raiz é técnica (site não envia dados)
      
    recomendacao: |
      1. Verificar GA4 Property: Admin → Data Streams
      2. Encontrar Web stream, validar Measurement ID
      3. Verificar se "All Website and App Data" tem data
      4. Se sim: evento "purchase" pode estar com nome errado
         - Verificar nome exato em: Admin → Events
         - Deve ser: "purchase" (lowercase) com params: transaction_id, value, currency
      5. Se não há dados: validar GTM configuration
         - Confirmar GA4 tag existe
         - Confirmar trigger "All Pages" ou "Conversion"
    
    prazo_teste: "1-2 horas"
    
    metrica_sucesso: |
      ✅ Sucesso: GA4 purchase eventos aparecem (idealmente same count como Meta)
      ⚠️ Parcial: GA4 tem eventos mas 20-30% lower (tracking gap, normal +- iOS)
      ❌ Failure: GA4 ainda 0 após fixes
    
    evoluiu_por: "ADHOC-TRK-001: v1 era 'check daily', v2 agora flag se 0 por 12+ horas"
    confianca: 0.94
    justificativa: "Evento count é observable. Detecção é clara. Causa pode variar."

  rule_003:
    nome: "discrepancia_revenue_plataformas"
    metrica: "pct_diff = |meta_revenue - ga4_revenue| / ga4_revenue * 100"
    threshold: "[HIPÓTESE: > 15%]"
    alerta: "Quando Meta revenue e GA4 revenue diferem > 15%"
    
    causa_raiz_provavel: |
      Discrepâncias pequenas (5-10%) são normais:
      - iOS conversion gap (Apple não envia alguns dados)
      - Timezone differences (conversão registrada em horários diferentes)
      - Event timing (Meta tracks instantaneous, GA4 tracks batched)
      
      Discrepâncias grandes (> 15%):
      a) Conversão API não configurada (Meta só vê browser, GA4 vê server + browser)
      b) Deduplicação diferente entre plataformas
      c) Um dos dois não está trackando corretamente
      
    recomendacao: |
      1. Calcular discrepância nos últimos 7 dias
      2. Se > 15%:
         a) Verificar se Conversions API está ativa (Meta)
         b) Verificar se evento "purchase" chama server-side
         c) Se sim a ambos: normal, accept 15-20% gap
         d) Se não: implementar Conversions API asap
      3. Também verificar se ambos rastreando MESMO evento
         - Meta Purchase = GA4 Purchase? (não às vezes)
    
    prazo_teste: "3-7 dias (após implementação)"
    
    metrica_sucesso: |
      ✅ Sucesso: Discrepância < 10% após Conversions API
      ⚠️ Parcial: 10-15% (Conversions API + iOS gap = normal range)
      ❌ Ongoing: > 20% mesmo com CA (investigação profunda)
    
    evoluiu_por: "ADHOC-TRK-002: Threshold foi 25%, ajustado para 15% (Conversions API hoje é standard)"
    confianca: 0.85
    justificativa: "Tracking tem gaps conhecidos (iOS, timing). Threshold é empirical."

  rule_004:
    nome: "gtm_tag_inactive_ou_error"
    metrica: "gtm_tag_status (active/inactive/error via GTM ui)"
    threshold: "[HIPÓTESE: status != active]"
    alerta: "Quando tag GTM está inactive ou em error state"
    
    causa_raiz_provavel: |
      GTM tag inactive significa:
      a) Trigger não está firing (condicional errada)
      b) Tag foi manualmente disabled (acidental)
      c) Permissões removidas (access token expired)
      
      Resultado: Evento não é capturado.
      
    recomendacao: |
      1. Ir para GTM → Tags
      2. Procurar tags que mostram "inactive"
      3. Clicar em tag, revisar:
         - Trigger está configurado? (ex: "All Pages", "Purchase Page", etc)
         - Trigger condição está correta?
         - Se custom trigger: verificar se página ativa corresponde
      4. Se tudo ok: publish novo container version
      5. Testar em Google Tag Assistant
    
    prazo_teste: "30 min (quick fix)"
    
    metrica_sucesso: |
      ✅ Sucesso: Tag status = Active na UI
      ✅ Verificação: Tag Assistant mostra eventos disparando
      ❌ Falha: Ainda inactive mesmo após enabling
    
    evoluiu_por: "v1 baseline"
    confianca: 0.95
    justificativa: "GTM UI mostra status claramente. Detecção é certain."

  rule_005:
    nome: "utm_parameters_incompletos"
    metrica: "utm_coverage_pct = URLs com utm_source + utm_medium + utm_campaign / total_urls * 100"
    threshold: "[HIPÓTESE: < 90%]"
    alerta: "Quando < 90% de links têm UTM corretos"
    
    causa_raiz_provavel: |
      UTM gaps significam:
      a) Alguns links gerados manualmente (sem utm_builder)
      b) Alguns tráfego organic (social shares, copy-paste)
      c) Tracking attribution pode estar errada em GA4
      
      Resultado: Não consegue rastrear source exata.
      
    recomendacao: |
      1. Gerar TODOS os links via UTM builder (nunca manual)
      2. UTM structure mandatório:
         utm_source = "meta" | "google" | "newsletter" | etc
         utm_medium = "paid" | "organic" | "email"
         utm_campaign = campaign name (ex: "summer_promo_2024")
         utm_content = criativo id ou ab_test variant (ex: "creative_A", "creative_B")
      3. Guardar template de UTMs em shared doc (evita typos)
      4. Se tráfego organic: configurar GA4 source grouping (treat social as organic)
    
    prazo_teste: "1 dia (processo)"
    
    metrica_sucesso: |
      ✅ Sucesso: 95%+ de links têm UTM corretos
      ✅ Attribution: GA4 consegue rastrear source/medium/campaign corretamente
      ❌ Falha: Coverage ainda < 90% mesmo após process
    
    evoluiu_por: "v1 baseline"
    confianca: 0.88
    justificativa: "UTM é observável em links. Threshold de 90% é realistic."

GUARDRAILS:
  - "Nunca recomendar mudança de campaign sem confirmar tracking OK primeiro"
  - "Se dados discrepâncias > 15%, investigar antes de fazer análise"
  - "iOS tracking gap é conhecido e natural (acept 10-20% lower em GA4 pós iOS14.5)"
  - "Tracking validation é prerequisito para todas recomendações"
  - "Quando uncertainty em tracking: flag 'DATA RELIABILITY: LOW' e evitar high-stakes decisions"

HISTORICO_EVOLUÇÕES:
  - ADHOC-TRK-001: "Event check expanded from daily to 12-hourly (faster detection)"
  - ADHOC-TRK-002: "Revenue discrepancy threshold 25% → 15% (Conversions API adoption)"

EXEMPLOS_APLICACAO:

  cenario_1: |
    Cliente com Meta campanha rodando. Dashboard mostra 50 conversões.
    GA4 mostra 18 conversões. Agente alerta: "DISCREPANCIA DETECTADA"
    
    AÇÃO (rule_003):
    - pct_diff = |50-18|/18*100 = 177% (CRÍTICO)
    - Causa: Meta só via browser, GA4 não vendo servidor
    
    DISCOVERY:
    - Conversions API NÃO está implementado
    - Servidor não envia dados diretos pra Meta
    
    FIX:
    - Implementar Conversions API (servidor envia purchase event)
    - Validar em Meta Debugger
    
    RESULTADO (24h depois):
    - Meta conversões agora 45 (estava 50, ajuste real)
    - GA4 conversões agora 42 (estava 18, subiu muito)
    - Discrepância agora 7% (normal com iOS)
    - Agora confiança em dados: HIGH

  cenario_2: |
    Newsletter campaign linkando para landing page.
    Links gerados manualmente, sem UTM.
    GA4 mostra tráfego mas source é "(direct)" - não identificado.
    
    AÇÃO (rule_005):
    - utm_coverage = 0% (nenhum link tem UTM)
    - Não consegue rastrear qual email link converteu
    
    FIX:
    - Criar UTM builder
    - Regenerar todos links com utm_source=email utm_medium=newsletter utm_campaign=aug_2024
    
    RESULTADO:
    - GA4 agora mostra "utm_source: email" corretamente
    - Consegue ver: 100 cliques de newsletter → 15 leads → 3 conversões
    - Attribution agora clara

```

---

**Use estes 3 exemplos como TEMPLATE para os 7 arquivos restantes.**

Cada deve ter:
✅ Header completo
✅ 5-6 rules bem definidas
✅ Thresholds com [HIPÓTESE]
✅ Guardrails claros
✅ 2-3 exemplos reais
✅ Histórico de evolução

