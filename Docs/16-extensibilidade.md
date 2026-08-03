# 16 — Extensibilidade: Google Ads, CRM e Escala

> **Consolidação (auditoria de prontidão, 2026-07-31):** adicionado §16.4, mini-ADR avaliando BigQuery/warehouse-first (achado de pesquisa externa) contra o caminho já decidido (PostgreSQL local → Supabase, doc 03 §3.4) — avaliado e não adotado como store primário, ver detalhes.
> **Mudança de motor (2026-07-31, mesma sessão):** §16.3 (degrau de 100 clientes) revisado — o banco já é PostgreSQL com RLS desde o MVP (ADR-3), então o degrau de escala deixou de exigir migração de motor/schema; o que resta é hospedagem e operação, não isolamento de dado.
> **Rigor profissional de mídia paga (2026-08-02):** adicionados §16.5-§16.13, extraídos de uma especificação externa de agente de performance marketing multi-cliente (`especificacao_agente_performance.html`, avaliada em sessão de 2026-08-02) — deliberadamente **sem** SaaS multiusuário, sem CRM/WhatsApp e sem execução automática na conta (o operador descartou os dois primeiros; o terceiro já é vedado pela regra 1 do `CLAUDE.md`/guard-rail G1). O que sobrou é o que se aplica a um operador único, sem escrita real, mantendo o objetivo do Sentinela — só com mais rigor de funil, experimentação e economia da conta. Nada aqui é implementado agora, mesma disciplina de §16.1-16.4.

> Documento novo (revisão de planejamento completo, 2026-07-31). **Nada aqui é implementado agora.** O objetivo é só garantir que as escolhas de schema/arquitetura do MVP não fechem portas que o norte estratégico do projeto já sinaliza como prováveis — para que, quando chegar a hora, não seja preciso reescrever o que já existe.

## 16.1 Google Ads como segundo módulo de plataforma

**Problema de fundo:** o schema atual (doc 03) é implicitamente Meta-only — `ad_accounts.id` no formato `act_<n>`, `entity_type` com vocabulário da Meta (`campaign/adset/ad`), checklist (doc 04) com `check_id`s e regras pensados só para a hierarquia da Meta. Google Ads tem conceitos parecidos, mas não idênticos: campanhas existem, mas "ad group" não é exatamente "adset" (targeting funciona diferente), e tipos de campanha como Performance Max nem têm ad groups. Extensibilidade real não é "trocar o nome de uma coluna" — é decidir onde a abstração pode ser genérica e onde ela **não deve fingir que é**.

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. **Coluna `platform` em `ad_accounts`** (`ENUM('meta','google_ads')`, aditiva) — toda outra tabela com `ad_account_id` herda a plataforma via join, sem duplicar a coluna (evita a plataforma de uma linha divergir da plataforma da conta, um bug de sincronização bobo e evitável).
2. **`entity_type` ganha `'ad_group'` como valor novo**, ao lado de `'adset'` — não reaproveitar `'adset'` para os dois, mesmo sendo tentador, porque `learning_stage`/`targeting_summary` (campos que hoje só existem para adsets da Meta) não têm equivalente direto em ad groups do Google Ads; misturar os dois no mesmo rótulo obrigaria toda leitura futura a checar `platform` de qualquer forma — melhor deixar explícito no dado.
3. **Segundo cliente HTTP de plataforma:** `src/google_ads/client.py`, com o mesmo princípio do guard-rail G1 (doc 07) — somente leitura nesta primeira extensão (o padrão de maturidade de Meta, MVP→Fase2→Fase3→Fase4→Fase5, se repetiria para Google Ads, não seria herdado "de graça" — escrita em uma plataforma nova é uma decisão de risco nova, não uma consequência automática de já ter escrita em outra).
4. **Checklist com `platform:` por check** (doc 04): a maioria dos checks de orçamento/tracking (BUD-*, TRK-01) são conceitualmente cross-plataforma (CPA em anomalia é CPA em anomalia, venha de onde vier); os de estrutura (STR-*, aprendizagem/adset) são Meta-específicos até uma versão futura do checklist definir o equivalente para Google Ads.
5. **`get_benchmarks` segmentado por `platform`** (doc 02, C7) — comparar CPA de Meta com CPA de Google Ads sem segmentar seria comparar coisas de natureza diferente (leilões, públicos e formatos diferentes).
6. **Checks novos, cross-plataforma, só fazem sentido depois de ambas existirem:** ex. "mesma verba de aquisição split entre plataformas está desbalanceado frente ao CPA relativo de cada uma" — candidato de checklist v2, não v1.1 (doc 04 §4.5), porque depende do módulo Google Ads existir primeiro.

**Critério para priorizar esta extensão:** demanda real de um cliente que já roda em Google Ads além de Meta — não é um exercício de generalização especulativa antes de existir esse caso.

## 16.2 CRM — fechar o ciclo lead → venda

**Problema de fundo:** hoje, para clientes de geração de leads, o "evento principal" (`clients.primary_event`) é a captura do lead (Meta Pixel/CAPI, GA4 key event) — mas o resultado de negócio real (proposta, venda fechada, valor do contrato) acontece **depois**, em um CRM que o Sentinela não vê. Isso significa que o agente hoje otimiza um proxy (custo por lead), não o resultado real (custo por venda) — uma limitação que os próprios docs de checklist já reconhecem implicitamente ao nunca prometerem CAC real, só CPA/ROAS baseados no evento configurado.

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. **Adaptador por CRM, não um cliente genérico:** ao contrário de Meta/Google Ads (que compartilham o conceito de "plataforma de anúncios"), CRMs variam demais entre si (RD Station, HubSpot, Pipedrive, sistemas proprietários de cliente) para um cliente único fazer sentido. Cada integração é um adaptador (`src/crm/<nome>/client.py`) que só precisa produzir uma forma canônica de saída.
2. **Tabela canônica `crm_deals`** (aditiva, futura): `client_id`, `external_deal_id`, chave de junção com o lead original (mesma disciplina de UTM/id do doc 05 §5.3 — o mesmo risco de junção frágil se aplica, e se soma: agora são 3 sistemas, não 2, que precisam propagar o mesmo identificador), `stage`, `value`, `closed_at`, `source_campaign`.
3. **Novo tipo de check (v2 do checklist, não antes):** taxa real de lead→venda por campanha/conjunto; CAC real vs. CPA aparente. Só faz sentido depois que houver dado suficiente de pelo menos um cliente com CRM integrado.
4. **[FATO — restrição que não muda com a extensão]** Dados de CRM tipicamente incluem PII de leads (nome, telefone, e-mail) — isso é uma categoria de dado que o Sentinela hoje **explicitamente não guarda** (doc 07 §7.4, LGPD: "nenhum dado pessoal de audiência"). A extensão de CRM **não deve mudar essa regra**: o adaptador de CRM traz só dados agregados de funil (contagens, valores, estágios), nunca campos de identificação pessoal do lead — o CRM continua sendo o sistema de registro de PII; o Sentinela só enxerga o funil.

**Critério para priorizar esta extensão:** um cliente concreto, com um CRM concreto nomeado, e uma necessidade de negócio de medir CAC real — não antes disso.

## 16.3 Escala: 1 → 10 → 100 clientes

**[HIPÓTESE — validar na prática]** Os números de corte abaixo (10, 100) são âncoras de planejamento, não medições — servem para nomear degraus onde algo muda de categoria, não como previsão exata de quando cada problema aparece.

### Degrau atual — 1 cliente
Sem tensão nenhuma: PostgreSQL local com RLS, operador único, coleta sob demanda. Este é o cenário para o qual o MVP inteiro (docs 01-10) foi desenhado.

### Degrau 10 clientes
| Dimensão | O que muda |
|---|---|
| Banco | Nenhuma mudança estrutural necessária — volume (10 contas × ~3 níveis × algumas centenas de entidades × 90 dias) ainda é pequeno para Postgres local, e o isolamento por `client_id` já é RLS desde o dia 1 (não é mais um risco crescendo com o número de clientes, como seria no plano MySQL). |
| Coleta (Fase 2, doc 12) | `scripts/monitor_daily.py` iterando 10 contas precisa respeitar rate limit **agregado**, não só por conta (doc 10, risco #3) — coleta sequencial com pausas, não paralela sem controle. |
| Custo de tokens (doc 12 §12.6) | Escala ~linearmente ×10 — recalcular o orçamento estimado antes de ligar monitoramento para todos de uma vez. |
| Dashboard (doc 11) | Passa a ser genuinamente útil (não só "bonito de ter") — contexto de 10 clientes não cabe confortavelmente na cabeça de quem só usa o chat. |
| `get_benchmarks` (doc 02 C7) | O piso `n≥5` (por conta, com `COUNT(DISTINCT client_id)`) começa a ser atingível de verdade, não teórico. |
| Operação | Ainda 1 operador; ainda cabe no fluxo de decisão via chat (doc 06), só que com mais sessões por dia. |

### Degrau 100 clientes
Com Postgres+RLS já nativo desde o MVP (ADR-3, doc 03 §3.3), este degrau ficou mais leve do que era no plano MySQL — o isolamento por cliente deixa de ser um item da lista, porque já está resolvido estruturalmente há muito tempo antes de chegar aqui. O que resta é infraestrutura e operação, não schema:

| Dimensão | O que muda | Gatilho já documentado |
|---|---|---|
| Banco | Nenhuma mudança de motor nem de schema — RLS já isola os 100 clientes desde a migration inicial. O que muda é só **hospedagem** | Migração de local para Supabase (doc 03 §3.4) — infraestrutura, não schema |
| Operação/decisão | Um único operador aprovando decisões de 100 contas via chat (doc 06) deixa de ser realista — implica mais de um operador | Mesmo critério de gatilho da migração de hospedagem já registrado (doc 03 §3.4) — não é uma decisão nova |
| Credenciais | Autenticação `trust` local deixa de ser aceitável (múltiplos operadores, mais superfície) — os roles `sentinela_mcp`/`sentinela_dashboard` já existem desde o dia 1 (doc 03 §3.3), só passam a exigir senha real | Doc 03 §3.3/§3.4 já preveem isso como parte da migração a Supabase, não como trabalho novo |
| Execução do cron (doc 12) | Rodar em Windows Task Scheduler na máquina do operador pressupõe a máquina ligada e disponível no horário — em 100 clientes, isso deixa de ser um detalhe operacional tolerável e empurra a pergunta que o MVP deliberadamente adiou: alguma peça (pelo menos o monitoramento) provavelmente precisa de um host sempre ligado, não hospedado na máquina pessoal | Doc 01 §1.4: "nada roda hospedado no MVP" — esta é a premissa que deixa de se sustentar neste degrau |
| Backup/continuidade | Perder o banco local em 1-10 clientes é contratempo; em 100 clientes geridos como negócio, é risco de continuidade | Não havia gatilho documentado antes — registrado aqui pela primeira vez: backup automatizado deixa de ser opcional a partir do degrau de "operação real com múltiplos clientes pagantes", independentemente do número exato |
| `get_benchmarks_agg` (doc 03 §3.3) | Agregados ficam estatisticamente mais confiáveis; a função `SECURITY DEFINER` já aplica o piso `n≥5` e a regra de dominância desde o dia 1 — nenhuma mudança necessária neste degrau | Já resolvido (doc 02 C7, doc 03 §3.3) — citado aqui só para registrar que este degrau não reabre a questão |

**Leitura consolidada:** o único problema estrutural real que sobra em 100 clientes é **humano/operacional** (mais de um operador) e de **infraestrutura** (hospedagem, backup) — não mais de isolamento de dado, que a escolha por Postgres com RLS (ADR-3) já resolveu antes de qualquer cliente adicional existir. Este documento não decide **quando** buscar escala; documenta **o que ainda falta** quando ela vier.

## 16.4 Mini-ADR — BigQuery/warehouse-first: avaliado, não adotado como store primário

**Contexto:** pesquisa externa sobre o estado da arte em agentes de mídia paga apontou o padrão "warehouse-first" (BigQuery ou equivalente como camada de verdade) como prática comum em ferramentas de analytics de mídia paga em escala.

**Alternativas consideradas:**
1. Adotar BigQuery como substituto do caminho já definido (ADR-3: PostgreSQL local → Supabase, doc 03 §3.4).
2. Citar BigQuery explicitamente no doc 16 como alternativa ao Postgres no caminho de migração transacional.
3. Não adotar como store primário; citar como possível **espelho analítico** complementar, só relevante no degrau de escala de 100 clientes (§16.3), sem mudar o caminho já decidido.

**Decisão: (3).**

**Justificativa:** o Sentinela tem um padrão de escrita transacional, frequente e de linha única que não combina bem com o modelo do BigQuery — `decisions` é append-only com trigger de proteção (doc 03 §3.2), `executions`/`recommendations` recebem updates de status item a item, e o dashboard (doc 11) faz consultas pequenas e frequentes de um único operador. BigQuery é otimizado para o oposto: cargas analíticas em lote, sobre grandes volumes, cobradas por dado escaneado por consulta — cada consulta pequena e frequente do dashboard teria custo desproporcional ao valor entregue, e não haveria ganho de performance real no volume do MVP ou mesmo no degrau de 10-100 clientes (doc 16 §16.3 já conclui que o volume técnico não é o gargalo nesses degraus — o gargalo é humano/operacional). Substituir Postgres por BigQuery no caminho de migração (alternativa 1) trocaria uma peça que já resolve o isolamento por `client_id` de forma nativa (RLS, doc 03 §3.3) por uma que não tem esse conceito no mesmo sentido e não é feita para esse padrão de acesso.

**Onde BigQuery poderia genuinamente ajudar (não implementar agora):** se o Sentinela um dia precisar de análises cross-cliente pesadas e ad-hoc (ex.: um analista de dados explorando padrões de centenas de clientes, consultas não previstas em `queries.py`), um **espelho** — export periódico de `metrics_daily`/`diagnoses`/`recommendations` para um warehouse, mantendo Postgres como sistema transacional de origem — seria a forma correta de adotar, não uma substituição. Isso é conceitualmente parecido com o próprio `get_benchmarks_agg` (doc 03 §3.3), só que para análises que a função não antecipa.

**Condição de reavaliação:** necessidade real e nomeada de análise ad-hoc cross-cliente em volume que `get_benchmarks`/dashboard não resolvam — mesmo critério de "demanda nomeada, não especulação" usado no restante deste documento (§16.1, §16.2). Até lá, o caminho de migração transacional permanece exclusivamente PostgreSQL local → Supabase (doc 03 §3.4), sem alternativa em aberto.

## 16.5 Objetivo, meta e economia da conta

**Problema de fundo:** hoje o Sentinela lê `target_cpa` por cliente (quando confirmado — Docs/19 §2.7, ainda pendente para `brazilleads`), mas não tem estrutura para métrica secundária (restrição, ex. volume mínimo), meta com prazo/limite tolerável, nem qualquer noção de margem/lucro real. Todo ROAS/CPA citado hoje é relativo à plataforma, nunca ao break-even do negócio do cliente — um ROAS "bom" na Meta pode ser prejuízo real sem esse dado, e o agente não tem como saber disso.

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. Campos novos em `clients` (aditivo): `metrica_primaria` (enum: `cpa|roas|cac|ticket_medio`), `metrica_secundaria_restricao` (texto estruturado, ex. `"volume_minimo: 30 leads/mes"`), `meta_valor_alvo`, `meta_limite_tolerável`, `meta_prazo_dias`.
2. Campo `margem_liquida_pct` (nullable, informado manualmente pelo operador — não há CRM para derivar isso, §16.2). Quando presente, toda menção a ROAS no diagnóstico calcula `break_even_roas = 1 / margem_liquida_pct` e sinaliza explicitamente quando o ROAS reportado está acima da meta mas abaixo do break-even.
3. Quando `margem_liquida_pct` é NULL: diagnóstico segue funcionando (não é bloqueante), mas todo output que cita ROAS declara explicitamente "break-even não calculável — margem não informada", em vez de silenciar a limitação.
4. `modo_volume` (boolean, default `true` quando não há sinal de qualidade de lead além do evento de conversão configurado) — mesma limitação já reconhecida implicitamente em doc 02 (nunca promete CAC real, só CPA/ROAS pelo evento configurado), agora declarada explicitamente no output em vez de implícita.

**Critério para priorizar:** barato (poucas colunas aditivas + lógica de cálculo simples) e de alto valor para qualquer cliente pago — bom candidato a próximo P1 depois que o bloqueio da API Meta (Docs/19 §4) for resolvido.

## 16.6 Funil e rigor experimental

**Problema de fundo:** o checklist mecânico (doc 04) detecta anomalia pontual (CPA fora da curva, queda de conversão), mas não tem noção de "gargalo de etapa do funil" nem critério estatístico para avaliar se um teste A/B que o operador rodou manualmente é conclusivo. `checklists/skills/funil_diagnostico_v1.yaml` (gerado em 2026-08-02) já cobre o primeiro; falta o segundo.

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. `checklists/skills/funil_diagnostico_v1.yaml` — usar como já desenhado (`status_integracao: mecanico`) e, quando priorizado, promover as regras a `check_id` real em `auditoria_v1.yaml` com handler em `src/analysis/anomalies.py` (exige teste de isolamento, CLAUDE.md seção Convenções, por tocar `client_id`).
2. Módulo novo `src/analysis/significance.py`: teste de proporção (z-test de duas amostras) para comparar duas variantes (ex. dois criativos, duas LPs) que o operador já rodou — entrada é contagem de conversões/tentativas por braço, saída é `resultado: vencedor|perdedor|inconclusivo` + intervalo de confiança. O agente **nunca cria o split de tráfego** — só avalia dado que já existe em `metrics_daily`/GA4.
3. Guardrail de aplicação (não de código): nunca declarar "vencedor" sem volume mínimo por braço — reaproveitar os mesmos `gates` já existentes em `auditoria_v1.yaml` (ex. `min_conversions_cpa: 8`) em vez de inventar novos.
4. Guardrail "uma variável por vez" aplicado a `save_recommendation`: se duas recomendações abertas e não decididas tocam a mesma entidade (`campaign_id`/`adset_id`) simultaneamente, o agente sinaliza o conflito ao apresentar ao operador, em vez de deixar passar silenciosamente.

**Critério para priorizar:** o módulo de significância é código novo e isolado (não toca schema/RLS) — risco baixo, mas só compensa quando houver operador testando variantes de verdade (hoje ainda em bloqueio de API, Docs/19 §4).

## 16.7 Banco de experimentos e aprendizado cumulativo

**Problema de fundo:** a tabela `learnings` (doc 03 §3.2) já tem o essencial — `epistemic_status`, `scope` (cliente/geral), `evidence_refs` — mas `statement` é texto livre, sem taxonomia, e não captura estrutura de experimento (controle vs. variante, volume por braço, resultado categorizado).

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. Taxonomia controlada (vocabulário fechado, não schema novo — vive como validação em `write_save_learning`, não `CHECK` constraint rígido, para não travar migration): `angulo` (`dor|curiosidade|autoridade|prova_social|urgencia|beneficio`), `formato` (`imagem|video_curto|video_longo|carrossel`), `funnel_stage` (`topo|meio|fundo`). Aplicado como tags estruturadas dentro de `evidence_refs` (JSONB já existe, aditivo), não coluna nova.
2. Aprendizado por nicho **já tem mecanismo** — `get_benchmarks` com piso `n≥5` (doc 02 C7) já generaliza entre clientes de forma anonimizada, sem precisar de SaaS multiusuário. Falta só um campo `nicho`/`vertical` em `clients` (hoje implícito, não estruturado) para o benchmark segmentar por vertical, não só agregado geral.
3. Registro de experimento mais rico fica como **extensão de `evidence_refs`**, não tabela nova — menos migration, mesmo padrão já usado para linkar `recommendation_id`.

**Critério para priorizar:** baixo custo (maioria é convenção de uso + JSONB já existente, não migration pesada); valor cresce com o número de auditorias reais acumuladas — mais útil depois de várias auditorias, não antes.

## 16.8 Landing pages e diagnóstico cruzado

**Problema de fundo:** `checklists/skills/landing_page_cro_v1.yaml` (`status_integracao: processual`) já cobre o essencial, mas hoje depende inteiramente do operador informar dado manualmente — sem nenhuma fonte automática.

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. Sem Microsoft Clarity (não pedido, integração nova — ver §16.13) — mas `src/ga4/client.py` já existe e pode, se o cliente configurar os eventos certos, entregar `scroll_depth`, `bounce_rate`, `tempo_na_pagina` via `get_ga4_report`. Mudar `landing_page_cro_v1.yaml::METRICAS_PRIMARIAS` de "NÃO COLETADO" para "mecanico condicional" nesses itens específicos quando o GA4 do cliente tiver esses eventos configurados.
2. Avaliação de teste A/B de LP que o operador já rodou usa o mesmo módulo de significância do §16.6 — não duplicar lógica.

**Critério para priorizar:** baixo — é ajuste de metadado no YAML já existente, não código novo; fazer junto de qualquer revisão futura de `landing_page_cro_v1.yaml`.

## 16.9 Meta Ads — gestão de portfólio de criativos

**Problema de fundo:** `CRE-01` (fadiga, por frequência) e `STR-04` (overlap de público, proxy de saturação) já existem separados, mas nunca são apresentados como as duas faces do mesmo sintoma (CTR caindo) — o operador pode trocar o criativo errado quando o problema é público saturado, ou vice-versa.

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. Regra de apresentação (não `check_id` novo): quando `CRE-01` e `STR-04` disparam juntos para a mesma campanha, o diagnóstico apresenta os dois lado a lado e declara qual é mais provável (frequência alta + overlap alto → saturação de público, priorizar; frequência alta + overlap baixo → fadiga de criativo, priorizar). Decisão de apresentação, não de coleta.
2. ROAS marginal aproximado: `Δroas / Δspend` calculado sobre a série histórica já coletada (`metrics_daily`) em períodos de mudança de budget conhecida — aproximação, não teste de incrementalidade real (que exigiria criar grupo de controle na conta, ou seja, execução — fora do escopo nível 1-4, ver §16.13).
3. "Otimização local esgotada": quando o ROAS marginal aproximado (item 2) fica abaixo do break-even (§16.5) por N dias seguidos, o agente para de sugerir ajuste fino e declara explicitamente que a próxima ação precisa ser estrutural (nova oferta, novo público, nova etapa de funil).

**Critério para priorizar:** item 1 é barato (lógica de apresentação sobre dado já existente); itens 2-3 dependem de série histórica suficiente por cliente — só compensam com volume real de dado (mesma dependência do bloqueio de API, Docs/19 §4).

## 16.10 Onboarding e QA como leitura (sem lançar campanha)

**Problema de fundo:** o Sentinela não lança campanha (não escreve), então boa parte do "QA pré-lançamento" da especificação de origem não se aplica — mas a ideia de checklist técnico *antes* da primeira auditoria de um cliente novo é só leitura, e falta formalizar.

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. "Etapa 0" antes da primeira auditoria de um cliente novo: rodar TRK-01/02/03 isoladamente como checklist de prontidão (pixel/CAPI, GA4, UTM) antes de seguir para as demais seções — já é a ordem recomendada pelo `CLAUDE.md` ("tracking primeiro"), só falta nomear como etapa formal de onboarding em vez de implícita.
2. Thresholds do checklist parametrizados por vertical — já começou em `funil_diagnostico_v1.yaml::TABELA_BENCHMARK_REFERENCIA` (ecommerce/SaaS/lead_gen); estender a mesma ideia aos demais skills quando fizer sentido.

**Critério para priorizar:** item 1 é reorganização de fluxo existente, custo ~zero; pode ser feito a qualquer momento, independe de qualquer bloqueio.

## 16.11 Diagnóstico diário e qualidade de dado

**Problema de fundo:** `BUD-01`/`BUD-02`/`TRK-03` usam média móvel simples (14d) — não diferenciam variação normal de dia da semana (ex. segunda-feira sempre tem CPA mais alto) de anomalia real — e `clients.notes` é texto livre sem estrutura, então um evento externo relevante (feriado, mudança de política) pode não estar disponível de forma consultável no diagnóstico.

**[RECOMENDAÇÃO — desenho de extensão, não implementação]**
1. Evoluir a média móvel simples para uma que pondera por dia da semana (ex. comparar segunda-feira com segundas-feiras anteriores, não com a média geral dos 14 dias) — mudança em `src/analysis/anomalies.py`, mesmo `check_id`, só o cálculo interno muda (não é check novo).
2. Tabela nova `client_events` (aditiva): `client_id`, `data`, `tipo` (`feriado|mudanca_politica|promocao_concorrente|outro`), `descricao` — estruturado o suficiente para o agente citar como contexto ao interpretar uma anomalia, em vez de prosa livre perdida em `notes`.
3. Relatório diário com storytelling: texto gerado pelo agente ao fim de uma auditoria ("o que mudou, por quê, o que testamos, o que vem a seguir") salvo e exibido no dashboard (só leitura, sem novo tipo de rota — `src/dashboard/` continua só GET/HEAD, doc 11).

**Critério para priorizar:** item 2 é barato e desbloqueia contexto útil desde já (mesmo sem volume de dado); itens 1 e 3 valem mais com histórico acumulado.

## 16.12 Guardrails novos compatíveis com nível 1-4

**Problema de fundo:** a especificação de origem tem 20 guardrails (GR-01 a GR-20); a maioria (GR-01 a GR-06, GR-16, GR-17) já é coberta pelas regras invioláveis do `CLAUDE.md` ou pela filosofia de `checklists/skills/` (`epistemic_status`, `status_integracao`). Os que sobram e fazem sentido sem CRM/SaaS/execução:

**[RECOMENDAÇÃO — adoção como convenção de apresentação, não código]**
1. **Correlação ≠ causação** (GR-07): reforço terminológico — diagnósticos usam "associado a" para achado sem teste controlado, reservando "causou" só para quando há teste A/B avaliado (§16.6).
2. **Reconciliação obrigatória antes de performance** (GR-10): `TRK-01` passa a ser pré-requisito declarado, não só mais um check da lista — se `TRK-01` está em `critico`, qualquer diagnóstico de performance no mesmo ciclo declara explicitamente "confiabilidade de dado reduzida" antes de qualquer outra afirmação (já é o espírito de `tracking_mensuracao_v1.yaml`; formaliza como regra de apresentação do fluxo de auditoria, doc 04 §4.3, tracking sempre primeiro).
3. **Break-even sempre presente** (GR-12): qualquer menção a ROAS no diagnóstico inclui o break-even calculado (§16.5) ou declara explicitamente que não foi possível calcular.
4. **Saturação declarada, não esticada** (GR-20): já coberto em §16.9 item 3.

**Critério para priorizar:** convenção de apresentação, não código — pode ser adotado a qualquer momento como guia de estilo do diagnóstico, sem depender de nenhuma migration.

## 16.13 Fora de escopo (mesmo após o corte de SaaS/CRM/execução)

- **SaaS multiusuário/multiagência** — fora por decisão explícita do operador (2026-08-02).
- **CRM/WhatsApp** — já tratado em §16.2; critério de priorização é cliente nomeado com CRM concreto.
- **Microsoft Clarity** — não pedido; ficaria como integração nova (heatmap/rage click), mesmo status "especulativo" de `checklists/skills/google_ads_specifics_v1.yaml` até haver demanda nomeada.
- **Execução automática real na conta** (GR-13 da especificação de origem, "Fase 5") — contradiz `CLAUDE.md` regra 1 (guard-rail G1, `MetaReadOnlyClient` não tem cliente HTTP capaz de escrever). Nada neste documento reabre essa decisão.
- **Teste de incrementalidade real com holdout geográfico** — exigiria criar grupos de controle na conta, ou seja, execução; a aproximação de ROAS marginal (§16.9) é o substituto compatível com nível 1-4.
