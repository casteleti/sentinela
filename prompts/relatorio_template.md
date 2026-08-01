# Template do relatório final (docs/06-ciclo-decisao.md §6.3)

> Preencha este template com os dados reais da auditoria conduzida via
> `prompts/auditoria.md` e grave o resultado em
> `reports/<client_slug>_<data_iso>_<audit_run_id>.md`. Nunca deixe um placeholder
> `{{...}}` sem substituir — se um dado não existir, escreva explicitamente
> "não disponível" e a razão (ex.: token Meta ainda não configurado), nunca omita
> a linha silenciosamente.

```markdown
# Auditoria Meta Ads — {{cliente}} — {{data}}

audit_run_id: {{uuid}} · Contas: {{ad_account_ids}} · Período analisado: {{periodos}}

Gerado por agente (Níveis 1–3). Nenhuma alteração foi feita na conta.

## 1. Resumo executivo

{{3 a 6 frases: estado geral, o achado mais importante, a ação mais prioritária}}

Semáforo por área: Tracking {{⬤}} · Estrutura {{⬤}} · Orçamento {{⬤}} · Criativos {{⬤}}

(⬤ verde = sem achado atenção/crítico · ⬤ amarelo = há achado(s) atenção · ⬤ vermelho = há achado(s) crítico)

## 2. Confiabilidade dos dados (tracking primeiro)

Resultado de TRK-01..03:
- conv_meta = {{valor}} · conv_ga4 = {{valor}} · ratio = {{valor}} (faixa esperada: Meta 5%–40% acima do GA4)
- {{TRK-02: resumo de UTMs ausentes/fora do padrão, se houver}}
- {{TRK-03: queda de conversões, se houver}}

{{Se algum TRK-01/TRK-03 = crítico: bloco destacado avisando que as seções 3+ são
CONDICIONAIS a dados possivelmente corrompidos — não remover este aviso se aplicável.}}

## 3. Diagnóstico por área

{{Para cada achado registrado via save_diagnosis, ordenado por severidade
(crítico > atenção > info), no formato:}}

**[{{check_id}} · {{severidade}}] {{título curto do achado}}**
Evidência: {{metric}} = {{value}} vs. baseline {{baseline}} ({{delta_pct}}%, período {{period}}).
Leitura: {{interpretação com contexto do briefing do cliente — nunca só o número cru}}.

{{Se não houve achado numa seção do checklist, escrever explicitamente
"Nenhum achado atenção/crítico nesta seção" — não omitir a seção.}}

{{Se uma seção não pôde ser avaliada por falta de dado (ex.: warnings do snapshot),
escrever "Não avaliado — {{motivo}}" em vez de omitir.}}

## 4. Recomendações priorizadas

| # | Recomendação | Impacto | Esforço | Risco | Score | Diagnósticos-base |
|---|---|---|---|---|---|---|
| {{n}} | {{title}} | {{impact}} | {{effort}} | {{risk}} | {{priority_score}} | {{diagnosis_ids}} |

{{Para cada recomendação da tabela acima, nesta ordem de score (maior primeiro):}}

### {{n}}. {{title}}

- **Justificativa:** {{rationale}} — ancorada nos diagnósticos {{diagnosis_ids}}.
- **Hipótese de medição:** {{hypothesis}}
- **Prazo de reavaliação:** {{remeasure_after_days}} dias após execução.
- **Passo a passo de execução manual** no Gerenciador de Anúncios:
  1. {{passo 1}}
  2. {{passo 2}}
  3. {{...}}

## 5. Histórico considerado

**Rejeições anteriores relevantes:**
{{Para cada decisão anterior citada via query_history(kind="decisions") que se aplica
a esta auditoria: "{{data}} — {{título da recomendação}}: rejeitada por {{reason}}"}}

{{Se nenhuma rejeição anterior relevante: "Nenhuma rejeição anterior relevante encontrada."}}

**Aprendizados usados:**
{{Para cada learning citado via query_history(kind="learnings"):
"{{statement}} (status: {{epistemic_status}}, escopo: {{cliente|geral}})"}}

{{Se nenhum aprendizado aplicável: "Nenhum aprendizado prévio aplicável a esta auditoria."}}

## 6. Pendências e reavaliações

{{Recomendações de auditorias anteriores ainda aguardando decisão (status='proposta'),
execução (aprovada mas sem log_execution) ou medição (remeasure_on <= hoje e outcome NULL,
já tratadas na etapa 0 do prompts/auditoria.md — reportar aqui o que foi encontrado e o
resultado, mesmo que já processado no início desta sessão).}}

## 7. Anexo — parâmetros

- Versão do checklist: {{yaml version}} (`checklists/auditoria_v1.yaml`, atualizado em {{updated}})
- Gates de volume aplicados: {{gates do YAML — min_impressions_creative, min_conversions_cpa, min_spend_entity_x_target_cpa, min_days_series}}
- Janelas usadas: {{períodos consultados por ferramenta}}
- Avisos de coleta: {{warnings[] retornados por snapshot_account, se houver — nunca omitir se existirem}}
```

## Notas de preenchimento

- O arquivo final gravado em `reports/` é só o bloco markdown acima (sem este cabeçalho
  de instruções) — este documento é o template para o agente seguir, não o relatório
  em si.
- PDF: só gerar a partir do `.md` se o operador pedir explicitamente; o `.md` é o
  artefato canônico e versionável (doc 06 §6.3).
- Nunca insira um achado ou número na seção 3 que não tenha vindo de uma chamada real
  de `save_diagnosis` desta auditoria — o relatório é um espelho do que já foi
  persistido, não uma nova fonte de afirmações.
