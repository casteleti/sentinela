# 08 — Roadmap de Implementação Semana a Semana

> **Consolidação (auditoria de prontidão, 2026-07-31):** adicionada a seção final "Evolução do checklist após o MVP" — a pesquisa externa avaliada em `17-matriz-riscos-consolidada.md`/doc 00 apontou práticas de mercado com dezenas de checks; este documento precisava deixar explícito que o checklist da Semana 3 é a v1 (escopo fechado para o gate do MVP), não a versão final, e que seu crescimento é trabalho contínuo já suportado pelo formato existente (doc 04 §4.5, doc 09 §9.3), sem mudança estrutural. Nenhuma semana/DoD abaixo muda.

Cronograma-base: 6 semanas de dedicação parcial (planejamento §21). Cada entrega tem *definition of done* (DoD) verificável. Ordem pensada para que **cada semana termine com algo demonstrável**.

## Semana 1 — Acesso e esqueleto
Entregáveis:
1. App Meta + System User token `ads_read` funcionando (checklist humano, doc 07.2).
2. Repositório com estrutura do doc 01.2, `CLAUDE.md`, `.env.example`, migração `001_init.sql` aplicada.
3. `MetaReadOnlyClient` (G1 completo, com paginação e leitura dos headers de rate limit).
4. 3 ferramentas MCP no ar: `set_active_client`, `get_campaigns`, `get_insights` (nível campaign).
5. Prova de conceito descartável com MCP de terceiro (planejamento §23.2) — *timeboxed em 1 dia*.

DoD: no Claude Code, "liste as campanhas ativas do cliente X com gasto de 7 dias" responde com dados reais; `pytest tests/unit` verde incluindo o teste do G1; `GET /me/permissions` sem `ads_management`.

## Semana 2 — Coleta completa e banco vivo
Entregáveis: ferramentas A2–A7 e B1 completas (todos os fields do doc 02); `normalize.py`; `snapshot_account` (B2) com upsert e recoleta de 3 dias; `get_metrics_series` + `analysis/anomalies.py` (médias móveis, gates); middleware de logging (`tool_logs`).

DoD: `snapshot_account` de 1 conta real popula `entity_snapshots` e `metrics_daily` (90 dias, 3 níveis) sem erro; rodar 2× no mesmo dia não duplica linhas; toda chamada aparece em `tool_logs` com parâmetros redigidos.

## Semana 3 — Checklist e primeiro diagnóstico
Entregáveis: `checklists/auditoria_v1.yaml` completo (doc 04); ferramentas C1–C2 e C6; `prompts/auditoria.md` conduzindo seções estrutura+orçamento+criativos; primeira auditoria de ponta a ponta (sem tracking) em conta real.

DoD: auditoria gera ≥1 diagnóstico com `evidence` completo e válido (pydantic) por seção aplicável; 100% das recomendações vinculadas a diagnósticos (SYN-02); flags mecânicas de `anomalies.py` reproduzíveis por teste com fixtures.

## Semana 4 — Tracking e ciclo de decisão
Entregáveis: GA4 (`get_ga4_report`, `reconcile.py`, checks TRK-01..03) — doc 05; ferramentas C3–C5, C7; `prompts/relatorio_template.md` (doc 06.3); fluxo 1→12 completo em sessão real, com decisões registradas.

DoD: relatório `.md` gerado em `reports/` com todas as 7 seções preenchidas; para 3 recomendações de teste, `decisions` contém aprovação/rejeição com motivo; TRK-01 calcula ratio Meta×GA4 de conta real e classifica na faixa; trigger append-only de `decisions` verificado por teste.

## Semana 5 — Validação (as 3 auditorias de teste)
Protocolo de validação (critérios de aceite do planejamento §19, operacionalizados):
1. Selecionar 3 contas reais **distintas em perfil** (ex.: e-commerce, geração de leads, ticket alto/baixo; pelo menos 1 com suspeita de problema de tracking).
2. Para cada conta, **antes** de rodar o agente: analista sênior produz auditoria independente (tempo livre; anotar horas gastas).
3. Rodar o agente (cronometrar a sessão).
4. Comparação cega item a item: cada apontamento do agente é classificado pelo sênior como `correto-relevante | correto-irrelevante | incorreto | duplicado`; cada apontamento do sênior ausente no agente vira `omissão` (e candidato a novo check no YAML).
5. Registrar tudo em `tests/validation/auditoria_<n>.md`.

DoD (gate de aprovação do MVP): sessão < 15 min por conta; **≥80% dos apontamentos do agente = correto-relevante** nas 3 contas; omissões críticas = 0 (omissões não-críticas viram backlog do YAML); zero linhas `WriteAttemptBlocked` ou chamadas não-GET nos logs; decisões das 3 auditorias registradas e recuperáveis por `query_history`.

## Semana 6 — Calibração e endurecimento
Entregáveis: ajustar thresholds do YAML com base na validação (PRs com justificativa — primeiro exercício real de versionamento do conhecimento); corrigir omissões críticas se houver; testes de regressão do checklist congelados sobre fixtures das 3 contas (doc 09.3); `README.md` de setup humano testado do zero por segunda pessoa (ou máquina limpa); decisão de gate da Fase 2 (planejamento §20) documentada em `docs/decisao-fase2.md`.

DoD: repositório clonável + setup < 1h seguindo o README; suíte completa verde; YAML v1.1 com changelog dos thresholds alterados e o **[HIPÓTESE]** removido apenas dos valores efetivamente calibrados.

## Evolução do checklist após o MVP (trabalho contínuo, não escopo fechado)

**[RECOMENDAÇÃO]** O checklist entregue na Semana 3 (v1, ~20 checks) e calibrado na Semana 6 (v1.1) **não é a versão final** — é o piso mínimo para o gate do MVP. Práticas de mercado observadas em ferramentas equivalentes usam volumes de checks bem maiores (múltiplas dezenas). Isto não exige nenhuma mudança estrutural para ser suportado:

- O formato YAML (doc 04) já é uma lista de itens por seção — adicionar o check nº 21, 50 ou 80 é o mesmo tipo de mudança que adicionar o nº 2, sempre via PR com changelog (doc 04 §4.5, mesmo padrão já usado para o candidato `TRK-04`).
- O teste de regressão (doc 09 §9.3) já é organizado por `check_id` contra fixtures congeladas — cresce linearmente com o número de checks, sem redesenho.
- **[HIPÓTESE — a validar quando o volume crescer de fato]** Em algum volume bem maior que os ~20 iniciais, pode valer a pena adicionar um campo `applies_to_objective` (ex.: nem todo check de e-commerce se aplica a um cliente de geração de leads) para evitar ruído de checks irrelevantes — mas isso é uma evolução a avaliar **quando o volume real de checks tornar isso um problema observado**, não uma antecipação especulativa agora.
- Consequência prática para o roadmap: crescer o checklist é backlog contínuo pós-MVP (mesmo bucket de "próxima fase" do doc 00 §0.4 que o dashboard e a Fase 2), não uma entrega fechada da Semana 3/6.
