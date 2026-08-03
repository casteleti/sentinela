# 06 — Ciclo de Decisão Implementado

## 6.1 As 14 etapas → chamadas técnicas

| # | Etapa (planejamento §15) | Ator | Implementação técnica | Registro |
|---|---|---|---|---|
| 1 | Seleção do cliente | **Humano** | Mensagem na sessão; agente chama `set_active_client(slug)` | `tool_logs` |
| 2 | Resolver conta(s) | Auto | `list_clients` → confirma `ad_account_id` com o operador se houver >1 | `tool_logs` |
| 3 | Coleta | Auto | `snapshot_account(ad_account_id)` (gera `audit_run_id = uuid4`) | `entity_snapshots`, `metrics_daily` |
| 4 | Normalização | Auto | Interna ao snapshot (`normalize.py`) | idem |
| 5 | Análise (checklist) | Auto | Loop sobre `auditoria_v1.yaml` seções 1–4; `get_metrics_series`, `get_ga4_report`, `analysis/*` | — |
| 6 | Diagnóstico | Auto | `save_diagnosis(...)` por achado, com `audit_run_id` | `diagnoses` |
| 7 | Histórico | Auto | `query_history(kind=decisions)` + `query_history(kind=learnings)`; citar rejeições e status epistêmico | `tool_logs` |
| 8 | Recomendações | Auto | `save_recommendation(...)` — hipótese e `remeasure_after_days` obrigatórios | `recommendations` |
| 9 | Entrega | Auto | Renderiza `prompts/relatorio_template.md` → grava `reports/<cliente>_<data>_<audit_run_id>.md` | arquivo + refs no banco |
| 10 | Decisão humana | **Humano** | Operador responde na conversa, por item ("aprovo 1 e 3; rejeito 2 porque…") | — |
| 11 | Registro da decisão | Auto | `log_decision(rec_id, decisao, decided_by, reason)` para **cada** item; agente confirma a lista registrada de volta ao operador | `decisions` (append-only) |
| 12 | Execução manual | **Humano** | Operador aplica no Gerenciador de Anúncios seguindo o passo a passo do relatório; ao terminar, informa na conversa → agente chama `log_execution(...)` | `executions` |
| 13 | Medição | Auto (sessão seguinte; cron na Fase 2) | Ao abrir sessão do cliente: `query_history(executions)` filtra `remeasure_on ≤ hoje AND outcome IS NULL` → `get_metrics_series` no período pós-execução → compara com a hipótese | `executions.outcome/result_summary` |
| 14 | Aprendizado | Auto | `save_learning(...)` com `epistemic_status` conforme resultado (`testado_1x` na 1ª confirmação; `validado` só com repetição; `refutado` se falhou) | `learnings` |

**Onde a interação humana fica registrada:** etapas 1 (`tool_logs` da seleção), 10–11 (`decisions`, com autor e motivo textual) e 12 (`executions`, com notas do que foi feito). O encadeamento `diagnosis → recommendation → decision → execution → learning` por chaves estrangeiras É a trilha de auditoria.

## 6.2 Regras de condução da sessão (para `prompts/auditoria.md`)

- O agente **não avança** da etapa 9 para a 11 sem decisões explícitas por item; itens sem decisão ficam `proposta` e reaparecem na próxima auditoria como pendências.
- Se TRK-01/TRK-03 = `critico`, o relatório abre com o alerta de dados e as recomendações de mídia são marcadas "condicionais à correção do tracking".
- Reavaliações pendentes (etapa 13) são a **primeira** coisa da sessão, antes de nova auditoria — fecha o ciclo antes de abrir outro.

## 6.3 Formato do relatório final (`prompts/relatorio_template.md`)

```markdown
# Auditoria Meta Ads — {{cliente}} — {{data}}
audit_run_id: {{uuid}} · Contas: {{ad_account_ids}} · Período analisado: {{períodos}}
Gerado por agente (Níveis 1–3). Nenhuma alteração foi feita na conta.

## 1. Resumo executivo
- 3–6 frases: estado geral, o achado mais importante, a ação mais prioritária.
- Semáforo por área: Tracking ⬤ · Estrutura ⬤ · Orçamento ⬤ · Criativos ⬤

## 2. Confiabilidade dos dados (tracking primeiro)
Resultado de TRK-01..03 com números (conv_meta, conv_ga4, ratio, faixa esperada).
Se crítico: aviso destacado de que as seções seguintes são condicionais.

## 2b. O que mudou desde a última coleta (doc 16 §16.11 item 3)
- `get_structural_changes`: entidades cujo status/orçamento mudou desde a coleta anterior — citar antes de atribuir uma variação de métrica a "performance" quando pode ser uma mudança estrutural já conhecida.
- `get_client_events`: eventos externos anotados no período (feriado, mudança de política, promoção de concorrente) — checar antes de interpretar uma anomalia como problema interno.
- Não é uma seção nova de template rígido: é lembrete de consultar as duas ferramentas antes de escrever a seção 3, para o relatório contar "o que mudou, por quê" com evidência, não só listar achados soltos.

## 3. Diagnóstico por área
Para cada achado (ordenado por severidade):
**[{{check_id}} · {{severidade}}] {{título}}**
Evidência: {{metric}} = {{value}} vs. baseline {{baseline}} ({{delta_pct}}%, período {{period}}).
Leitura: {{interpretação com contexto do briefing}}.

## 4. Recomendações priorizadas
Tabela: # · Recomendação · Impacto · Esforço · Risco · Score · Diagnósticos-base
Para cada uma:
- **Justificativa** (por que, ancorada nos diagnósticos)
- **Hipótese de medição:** "Se {{ação}}, esperamos {{efeito mensurável}} em {{N}} dias."
- **Prazo de reavaliação:** {{remeasure_after_days}} dias após execução.
- **Passo a passo de execução manual** no Gerenciador (etapa 12).

## 5. Histórico considerado
Rejeições anteriores relevantes (com motivo) · aprendizados usados (com epistemic_status e escopo).

## 6. Pendências e reavaliações
Recomendações anteriores aguardando decisão/execução/medição.

## 7. Anexo — parâmetros
Versão do checklist ({{yaml version}}), gates de volume aplicados, janelas usadas,
avisos de coleta (warnings do snapshot).
```

PDF: gerar a partir do Markdown apenas se o operador pedir (conversão local); o artefato canônico e versionável é o `.md` em `reports/`.
