# ⚡ QUICK START - Gerador de Skills

## 3 passos apenas:

### PASSO 1: Copie este prompt para Claude Code (ou chat)

```
Você vai gerar 10 arquivos YAML de skills para agente autônomo de mídia paga.

LEIA PRIMEIRO:
- Arquivo: PROMPT_GENERATOR_SKILLS_SUITE.md (instruções completas)
- Arquivo: EXEMPLOS_SKILLS_YAML.md (3 exemplos de qualidade)

DEPOIS GERE cada arquivo (seguindo EXATAMENTE o exemplo correspondente):

1. 02_funil_diagnostico_v1.yaml (use EXEMPLO 1 como referência)
   - Veja funil_diagnostico_v1.yaml em EXEMPLOS_SKILLS_YAML.md
   - Crie versão nova (pode adaptar mas manter estrutura)
   - Quality score deve ser 85+/100

2. 03_landing_page_cro_v1.yaml (use EXEMPLO 2)
   - Veja landing_page_cro_v1.yaml em EXEMPLOS_SKILLS_YAML.md
   - 6 rules sobre LP (load, headline, form, mobile, social proof)
   - Quality score deve ser 85+/100

3. 04_tracking_mensuração_v1.yaml (use EXEMPLO 3)
   - Veja tracking_mensuração_v1.yaml em EXEMPLOS_SKILLS_YAML.md
   - 5 rules sobre tracking (pixel, GA4, GTM, discrepância, UTM)
   - Quality score deve ser 85+/100

4. 05_criativos_copy_v1.yaml
   - Leia seção de SPECS em PROMPT (05_criativos_copy_v1.yaml)
   - 5 rules: CTR, fadiga, video_hook, copy_generic, underperforming
   - Quality score 85+/100

5. 06_oferta_proposta_valor_v1.yaml
   - Leia seção de SPECS (06_oferta_proposta_valor_v1.yaml)
   - 6 rules: CVR, CAC, garantia, urgência, oferta, prova_social
   - Quality score 80+/100 (business judgement envolvido)

6. 07_segmentacao_publicos_v1.yaml
   - Leia seção de SPECS (07_segmentacao_publicos_v1.yaml)
   - 6 rules: CPM, lookalike, cold/warm, overlap, exclusões
   - Quality score 85+/100

7. 08_meta_ads_specifics_v1.yaml
   - Leia seção de SPECS (08_meta_ads_specifics_v1.yaml)
   - 6 rules: relevance, frequency, placement, learning, CBO vs ABO
   - Quality score 85+/100

8. 09_google_ads_specifics_v1.yaml
   - Leia seção de SPECS (09_google_ads_specifics_v1.yaml)
   - 6 rules: quality_score, impression_share, search_terms, bid, budget
   - Quality score 85+/100

9. 10_ga4_gtm_setup_v1.yaml
   - Leia seção de SPECS (10_ga4_gtm_setup_v1.yaml)
   - 6 rules: GA4 events, properties, event_lag, duplicação, UTM
   - Quality score 85+/100

10. 11_VALIDATION_RULES.yaml
    - Leia seção VALIDATION_RULES em PROMPT
    - Define padrões de qualidade para TODOS os skills
    - Quality score 90+/100

GUARDRAILS CRÍTICOS:
✓ TODA regra precisa de [HIPÓTESE: valor] marcado no threshold
✓ Nunca usar termos genéricos: "otimizar", "melhorar", "aumentar"
✓ Sempre especificar: "bounce_rate > 50%" NÃO "performance baixa"
✓ Cada rule tem 9 campos: nome, métrica, threshold, alerta, causa_raiz, recomendação, prazo, sucesso, confiança
✓ Nenhuma causa raiz pode ser genérica
✓ Nenhuma recomendação sem métrica de sucesso
✓ Confiança é 0.0-1.0 (típico 0.75-0.95)
✓ Mínimo 2 exemplos reais por arquivo
✓ Mínimo 2 guardrails específicas por domínio

QUALIDADE ESPERADA:
- Average: 88/100
- Mínimo aceitável: 80/100
- Máximo esperado: 95/100

SALVAR TUDO EM:
/mnt/user-data/outputs/checklists/

VALIDAÇÃO:
- Todos YAML sem syntax errors
- Nenhum [HIPÓTESE] marcado sem valor
- Todos exemplos realistas
- Nenhuma recomendação vaga
- Quality score de cada arquivo calculado

Se TUDO ok: Gere SUMARIO_GERACAO.txt com estatísticas finais
```

---

### PASSO 2: Cole o prompt acima no Claude Code

**Clique em:** Claude Code ou chat → novo prompt

**Cole todo o texto** de PASSO 1

**Execute**

---

### PASSO 3: Valide e use

Quando completar:

```
✅ 10 arquivos YAML criados em /mnt/user-data/outputs/checklists/
✅ Todos com quality score 80+/100
✅ SUMARIO_GERACAO.txt com estatísticas
✅ Pronto integrar em agente
```

---

## 📊 O que você vai ter ao final

```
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

Total: 60 rules, 100% [HIPÓTESE] marked, 88+/100 quality, pronto produção
```

---

## 🎯 Tempo

**Total:** 45-60 minutos

**Resultado:** Base de conhecimento completa para agente autônomo rodar 24/7

---

**Começar agora? Copie o prompt de PASSO 1 e execute no Claude Code! 🚀**
