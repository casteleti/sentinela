# 16 — Extensibilidade: Google Ads, CRM e Escala

> **Consolidação (auditoria de prontidão, 2026-07-31):** adicionado §16.4, mini-ADR avaliando BigQuery/warehouse-first (achado de pesquisa externa) contra o caminho já decidido (PostgreSQL local → Supabase, doc 03 §3.4) — avaliado e não adotado como store primário, ver detalhes.
> **Mudança de motor (2026-07-31, mesma sessão):** §16.3 (degrau de 100 clientes) revisado — o banco já é PostgreSQL com RLS desde o MVP (ADR-3), então o degrau de escala deixou de exigir migração de motor/schema; o que resta é hospedagem e operação, não isolamento de dado.
> **Rigor profissional de mídia paga (2026-08-02):** adicionados §16.5-§16.13 (renumerado para §16.5-§16.16 em 2026-08-03, ver nota de auditoria abaixo), extraídos de uma especificação externa de agente de performance marketing multi-cliente (`especificacao_agente_performance.html`, avaliada em sessão de 2026-08-02) — deliberadamente **sem** SaaS multiusuário, sem CRM/WhatsApp e sem execução automática na conta (o operador descartou os dois primeiros; o terceiro já é vedado pela regra 1 do `CLAUDE.md`/guard-rail G1). O que sobrou é o que se aplica a um operador único, sem escrita real, mantendo o objetivo do Sentinela — só com mais rigor de funil, experimentação e economia da conta.
> **Primeira rodada de implementação (2026-08-03):** §16.5, §16.6 (itens 1-3), §16.7, §16.8, §16.9 (item 1), §16.10 (item 1) e §16.12 implementados de verdade — código, migrations `003`/`004`, testes (todos marcados `[IMPLEMENTADO]` na seção correspondente). §16.11 (tabela `client_events`) e as partes mais pesadas de §16.6/§16.9 (guardrail de recomendação concorrente, ROAS marginal) **ficaram fora desta rodada** — dependem de série histórica que ainda não existe em volume, ou de nova tabela com RLS + teste de isolamento, escopo maior que o resto. Suite completa (`pytest tests/unit tests/integration`) rodada e passando após cada mudança, não só no final.
> **Auditoria de cobertura + segunda rodada (2026-08-03, mesma sessão):** conferência linha a linha da especificação de origem contra este documento achou 7 lacunas reais (itens citados em conversa mas nunca escritos no arquivo, ou divergências nunca registradas). Fechadas nesta rodada: guardrails GR-01 a GR-20 mapeados individualmente (§16.12, achou GR-18 como gap novo — confiança explícita em `diagnoses`/`recommendations`, não implementado), roadmap cruzado (§16.14), decisão registrada de não ter hierarquia Cliente→Projeto (§16.15, não implementar — abstração prematura pós-corte de SaaS), divergência Bayesian/Sequential→z-test documentada (§16.6 + docstring), taxonomia expandida de 3 para 8 eixos (`analysis/taxonomy.py`), tagueamento por componente de LP (§16.8), skill novo `portfolio_criativos_v1.yaml` (bandit/fila de rotação, §21/23 da spec), geração assistida de copy como matriz (`criativos_copy_v1.yaml`), e `get_structural_changes` (tool B4, GR-14 — changelog real exposto ao agente, com teste de isolamento). Auth de Meta/Google Ads/GA4 explicitamente fora desta rodada, por pedido do operador — nada aqui chama API nova.
> **Terceira rodada — fecha tudo que restava (2026-08-03, mesma sessão):** os 5 itens que ainda faltavam foram implementados: migration `005` (`entity_type`/`entity_id`/`confidence` em `diagnoses`, `confidence` em `recommendations`) fecha GR-08 (guardrail de recomendação concorrente, `save_recommendation` retorna `concurrent_warning`, nunca bloqueia) e GR-18 (confiança explícita); `economics.py::marginal_roas`/`assess_saturation`/`assess_saturation_persistent` fecham §16.9 itens 2-3 (testado com dado sintético, validação real segue bloqueada pela API Meta); thresholds por vertical fechados seletivamente em §16.10 (oferta/criativos/segmentação — não em checks técnicos, que não variam por vertical); migration `006` (`client_events`, tools `add_client_event`/`get_client_events`) fecha §16.11 item 2 e GR-19, testado ponta a ponta contra o Postgres real; `detect_anomaly_weekday_aware` fecha §16.11 item 1 (função adicional, não troca o algoritmo de nenhum check já calibrado); `Docs/06` §6.3 ganha "2b. O que mudou desde a última coleta" fechando §16.11 item 3 (convenção de fluxo, não código). 174/174 testes passando (unit + integration), todas as migrations 001-006 aplicadas e validadas contra o Postgres local real. Nenhuma seção deste documento (§16.5-§16.16) segue com item pendente sem justificativa registrada — o que resta (Google Ads, CRM, Clarity, execução automática) é fora de escopo por decisão explícita (§16.16), não lacuna esquecida.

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

**[IMPLEMENTADO — 2026-08-03]**
1. Campos novos em `clients` (migration `003_metas_margem.sql`, aditivo): `metrica_primaria` (enum: `cpa|roas|cac|ticket_medio`), `metrica_secundaria_restricao`, `meta_valor_alvo`, `meta_limite_toleravel` (sem acento no nome da coluna, SQL), `meta_prazo_dias`.
2. `margem_liquida_pct` (nullable, informado manualmente pelo operador — não há CRM, §16.2). `src/analysis/economics.py::break_even_roas()` calcula `1 / margem_liquida_pct`; `assess_roas_vs_breakeven()` sinaliza explicitamente quando o ROAS reportado está acima da meta mas abaixo do break-even.
3. Quando `margem_liquida_pct` é NULL: `assess_roas_vs_breakeven()` retorna razão explícita "break-even não calculável — margem_liquida_pct não informada", nunca silencia.
4. `modo_volume` (boolean, `NOT NULL DEFAULT true`) — já grava `true` por padrão em todo cliente novo, declarando a limitação de imediato em vez de implícita.

Exposto via tool MCP `list_clients` (A1, `Docs/02` atualizado) — todos os campos `NULL` até o operador informar, testado de ponta a ponta contra o Postgres local (`acme`/`brazilleads`). Testes: `tests/unit/test_economics.py` (7 casos). **Não implementado nesta rodada:** nenhuma ferramenta MCP ainda escreve esses campos interativamente (só `write_upsert_client`, usado por `scripts/seed.py`) — perguntar ao operador e gravar via chat é próximo passo natural, não coberto aqui.

**Critério para priorizar:** feito — schema, cálculo e teste ponta a ponta prontos; falta só o operador popular os valores por cliente.

## 16.6 Funil e rigor experimental

**Problema de fundo:** o checklist mecânico (doc 04) detecta anomalia pontual (CPA fora da curva, queda de conversão), mas não tem noção de "gargalo de etapa do funil" nem critério estatístico para avaliar se um teste A/B que o operador rodou manualmente é conclusivo. `checklists/skills/funil_diagnostico_v1.yaml` (gerado em 2026-08-02) já cobre o primeiro; falta o segundo.

**[IMPLEMENTADO — 2026-08-03, itens 1-3]**
1. `checklists/skills/funil_diagnostico_v1.yaml` segue como estava desenhado (`status_integracao: mecanico`) — **não promovido** a `check_id` real em `auditoria_v1.yaml` nesta rodada (exigiria handler em `anomalies.py` + teste de isolamento por tocar `client_id`; fica como próximo passo).
2. `src/analysis/significance.py::two_proportion_z_test()` — z-test de duas proporções agrupado (`math.erf`, sem dependência nova de scipy/numpy). Entrada: conversões/tentativas por braço. Saída: `resultado: vencedor_a|vencedor_b|inconclusivo` + `p_value`/`z_score`. Nunca cria o split de tráfego. Testado: `tests/unit/test_significance.py` (6 casos).
3. Volume mínimo por braço reaproveita `min_conversions_cpa: 8` (mesmo default de `auditoria_v1.yaml`) como parâmetro `min_conversions_per_arm` — abaixo disso, `resultado` é sempre `inconclusivo`, mesmo que a diferença pareça grande (anti-peeking, testado explicitamente).

**Divergência registrada (auditoria de 2026-08-03):** a especificação de origem pedia Bayesian A/B ou Sequential Testing (permite checar o resultado a qualquer momento sem inflar falso-positivo). Implementado como z-test frequentista de ponto fixo em vez disso — mais simples, sem dependência nova. Trade-off explícito (documentado também no docstring de `significance.py`): o agente não deve reavaliar o mesmo teste repetidamente esperando o p-valor cair — isso reintroduziria o problema de peeking que Sequential Testing evita por desenho. Avaliar uma vez, com volume suficiente, tratar como definitivo para o ciclo.

**[IMPLEMENTADO — 2026-08-03, item 4 fechado]** Migration `005_diagnosis_entity_confidence.sql` adiciona `entity_type`/`entity_id` (nullable) a `diagnoses`. `save_diagnosis` ganha os dois parâmetros opcionais; `save_recommendation` chama `get_diagnosis_entities` + `get_open_recommendations_for_entity` e retorna `concurrent_warning` quando outra recomendação `proposta` já toca a mesma entidade — **nunca bloqueia**, só sinaliza (testado ponta a ponta contra o Postgres real, `acme`, e com teste de isolamento RLS em `tests/integration/test_isolation.py`).

**Critério para priorizar:** feito — módulo de significância, anti-peeking e guardrail de entidade concorrente prontos. Resta só a promoção do funil a `check_id` real em `auditoria_v1.yaml`, adiada por exigir handler novo em `anomalies.py` sem urgência (o skill já funciona como referência mesmo sem virar check mecânico).

## 16.7 Banco de experimentos e aprendizado cumulativo

**Problema de fundo:** a tabela `learnings` (doc 03 §3.2) já tem o essencial — `epistemic_status`, `scope` (cliente/geral), `evidence_refs` — mas `statement` é texto livre, sem taxonomia, e não captura estrutura de experimento (controle vs. variante, volume por braço, resultado categorizado).

**[IMPLEMENTADO — 2026-08-03, revisão do desenho original]** A recomendação original desta seção sugeria aplicar as tags dentro de `evidence_refs` — na implementação, isso se mostrou incompatível: `evidence_refs` já tem contrato documentado (doc 02/03) como `list[int]` de `recommendation_id`, e sobrecarregar o mesmo campo com tags quebraria esse contrato para leitores existentes. Implementado como coluna própria em vez disso:
1. `src/analysis/taxonomy.py` — vocabulário controlado + `validate_tags()`, validação em código (não `CHECK` rígido, para não travar migration a cada novo valor). **Expandido em 2026-08-03** de 3 para 8 eixos (igualando a taxonomia §17 da especificação de origem): `angulo` (dor|curiosidade|autoridade|prova_social|urgencia|beneficio), `formato` (imagem|video_curto|video_longo|carrossel|estatico|stories|reel), `funnel_stage` (topo|meio|fundo), `gatilho` (scarcity|social_proof|authority|reciprocity|commitment), `oferta` (desconto|bonus|garantia|trial|webinar|consulta), `cta` (agendar|comprar|baixar|falar_whatsapp|saber_mais), `layout_lp` (lp_longa|lp_curta|checkout|formulario_unico|multi_step), `prova` (depoimento|numero|logo|midia|caso).
2. Migration `004_learning_tags.sql` — `learnings.tags JSONB`, nullable, coluna própria. `write_save_learning`/tool MCP `save_learning` ganham parâmetro opcional `tags`, validado antes de gravar (`ValueError` se fora do vocabulário — nunca grava tag inválida silenciosamente).
3. Aprendizado por nicho **já tinha mecanismo** — `get_benchmarks` com piso `n≥5` (doc 02 C7) já generaliza entre clientes de forma anonimizada, sem precisar de SaaS multiusuário. Campo `nicho`/`vertical` estruturado em `clients` continua pendente (não implementado nesta rodada).
4. Registro de experimento mais rico (hipótese, controle vs. variante, volume por braço, resultado categorizado) continua **não implementado** — o campo `tags` cobre só a taxonomia, não a estrutura completa de experimento; ver `src/analysis/significance.py` (§16.6) para o julgamento estatístico, que hoje não se conecta a `learnings.tags` automaticamente.

**Critério para priorizar:** feito o essencial (taxonomia + coluna); registro de experimento completo e campo de nicho seguem como próximo passo, mais úteis depois de mais auditorias reais acumuladas.

## 16.8 Landing pages e diagnóstico cruzado

**Problema de fundo:** `checklists/skills/landing_page_cro_v1.yaml` (`status_integracao: processual`) já cobre o essencial, mas hoje depende inteiramente do operador informar dado manualmente — sem nenhuma fonte automática.

**[IMPLEMENTADO — 2026-08-03]**
1. `landing_page_cro_v1.yaml`: `status_integracao` de `processual` para `misto`; `bounce_rate_pct`/`form_start_vs_submit_pct` já traziam a nuance condicional desde a geração original, e `scroll_depth_pct`/`tempo_na_pagina_seg` foram adicionados como métricas condicionais novas — todos "mecanico condicional" via `get_ga4_report` quando o cliente tiver os eventos certos, "NÃO COLETADO" caso contrário. Ainda sem Microsoft Clarity (§16.16).
2. Avaliação de teste A/B de LP usa `src/analysis/significance.py` (§16.6) — mesma função, sem lógica duplicada.

**Gap fechado (auditoria de 2026-08-03):** tagueamento de componentes de LP (Parte VI §18 da especificação de origem — copy/visual/formulário/oferta tagueados individualmente) não tinha entrado no arquivo original. Fechado como seção `TAGUEAMENTO_COMPONENTES` em `landing_page_cro_v1.yaml`, usando o mesmo vocabulário de `analysis/taxonomy.py` (`cta`, `prova`, `oferta`, `layout_lp`) — processual, leitura do modelo sobre a LP informada pelo operador.

**Critério para priorizar:** feito — ajuste de metadado, sem código novo além do já entregue em §16.6/§16.7.

## 16.9 Meta Ads — gestão de portfólio de criativos

**Problema de fundo:** `CRE-01` (fadiga, por frequência) e `STR-04` (overlap de público, proxy de saturação) já existem separados, mas nunca são apresentados como as duas faces do mesmo sintoma (CTR caindo) — o operador pode trocar o criativo errado quando o problema é público saturado, ou vice-versa.

**[IMPLEMENTADO — 2026-08-03, item 1 + gap fechado]**
1. `src/analysis/anomalies.py::combine_fatigue_vs_saturation()` — regra de apresentação (não `check_id` novo, não entra em `CHECK_HANDLERS`, confirmado por `test_checklist_coverage.py` continuar passando sem drift). Cruza `AnomalyFlag` de `CRE-01` + `StructuralFlag` de `STR-04` e retorna `veredito: saturacao_publico|fadiga_criativo|overlap_sem_fadiga|nenhum`. Testado: `tests/unit/test_fatigue_vs_saturation.py` (4 casos).

**Gap fechado (auditoria de 2026-08-03):** distribuição bandit de criativos em lotes e fila de rotação catalogada (Parte VII §21/§23 da especificação de origem) tinham sido citadas na conversa mas nunca escritas em lugar nenhum. Fechado como novo skill `checklists/skills/portfolio_criativos_v1.yaml` — detecção mecânica de excesso de criativos simultâneos (`rule_001`, via `get_ads`+`metrics`), triagem por qualidade antes de performance (`rule_002`), cross-referência com `criativos_copy_v1.yaml::rule_004` para vencedor não escalado (`rule_003`), e lembrete de catálogo externo por tag (`rule_004`, processual — o banco de criativos completo vive fora da Meta).

**[IMPLEMENTADO — 2026-08-03, itens 2-3 fechados]** `src/analysis/economics.py::marginal_roas()`/`assess_saturation()`/`assess_saturation_persistent()` — `Δreceita/Δgasto` entre dois períodos, comparado ao break-even (§16.5). "Otimização esgotada" só é declarada quando `min_periods` (default 3) comparações **consecutivas** ficam abaixo do break-even — uma queda isolada não é suficiente (evita alarme por ruído). Testado com dado sintético: `tests/unit/test_economics.py` (+9 casos). **Validação com dado real do cliente ainda não é possível** (bloqueio de API, Docs/19 §4) — a função está pronta, mas nunca rodou contra série histórica de verdade.

**Critério para priorizar:** feito o código (isolado, sem tocar schema); validação real depende do bloqueio de API ser resolvido — mesma dependência de sempre.

## 16.10 Onboarding e QA como leitura (sem lançar campanha)

**Problema de fundo:** o Sentinela não lança campanha (não escreve), então boa parte do "QA pré-lançamento" da especificação de origem não se aplica — mas a ideia de checklist técnico *antes* da primeira auditoria de um cliente novo é só leitura, e falta formalizar.

**[IMPLEMENTADO — 2026-08-03, item 1]**
1. `CLAUDE.md`, seção "Fluxo padrão de auditoria", ganhou o passo `0`: rodar TRK-01/02/03 isoladamente como gate de prontidão antes da primeira auditoria de um cliente novo, declarando explicitamente ao operador se algo vier crítico antes de seguir.

**[IMPLEMENTADO — 2026-08-03, item 2 fechado]** Tabelas de benchmark por vertical adicionadas seletivamente — `oferta_proposta_valor_v1.yaml` (CVR), `criativos_copy_v1.yaml` (CTR), `segmentacao_publicos_v1.yaml` (CPM). **Deliberadamente não aplicado** a `tracking_mensuracao_v1.yaml`, `ga4_gtm_setup_v1.yaml`, `meta_ads_specifics_v1.yaml` nem `portfolio_criativos_v1.yaml` — são checks técnicos (pixel, GTM, ranking, distribuição de criativos) que não variam por vertical de negócio; forçar uma tabela ali seria ruído, não sinal.

**Gap fechado (auditoria de 2026-08-03):** geração assistida de copy como matriz de testes (Parte IX §30 da especificação de origem) tinha sido citada na conversa, mas não escrita em lugar nenhum. Fechado dentro de `checklists/skills/criativos_copy_v1.yaml` (seção `GERACAO_ASSISTIDA_DE_COPY`, não como item novo aqui) — matriz ângulo×formato usando o vocabulário de `analysis/taxonomy.py`, sempre nível 4 (texto para aprovação humana, nunca execução).

**Critério para priorizar:** feito — item 1, gap de geração de copy, e item 2 (thresholds seletivos) todos fechados nesta seção.

## 16.11 Diagnóstico diário e qualidade de dado

**[IMPLEMENTADO — 2026-08-03]** Estava adiada por ser o item de maior escopo (tabela nova com RLS); fechada nesta rodada.

**Problema de fundo:** `BUD-01`/`BUD-02`/`TRK-03` usam média móvel simples (14d) — não diferenciam variação normal de dia da semana (ex. segunda-feira sempre tem CPA mais alto) de anomalia real — e `clients.notes` é texto livre sem estrutura, então um evento externo relevante (feriado, mudança de política) pode não estar disponível de forma consultável no diagnóstico.

1. `src/analysis/anomalies.py::detect_anomaly_weekday_aware()` — compara o valor mais recente com a média dos MESMOS dias da semana em `reference_weeks` semanas anteriores (default 4), em vez da média geral dos últimos N dias. **Função adicional, não substitui `detect_anomaly`** nem troca o algoritmo de BUD-01/02/TRK-03 por padrão — trocar o cálculo de um check já calibrado `[HIPÓTESE]` é decisão separada, com PR próprio (doc 04 §4.1), não bundled aqui. Testado: `tests/unit/test_anomalies.py` (+4 casos, incluindo prova de que filtra por dia da semana e não só por posição na série).
2. Migration `006_client_events.sql` — tabela `client_events` (`client_id`, `event_date`, `tipo`, `descricao`), RLS + policy `client_isolation`, mesmo padrão de `ga4_metrics_daily`. Tools MCP novas: `add_client_event` (C8, escrita) e `get_client_events` (B5, leitura). Testado ponta a ponta contra o Postgres real (`acme`) + teste de isolamento RLS em `tests/integration/test_isolation.py`.
3. Relatório com storytelling: `Docs/06-ciclo-decisao.md` §6.3 ganhou a seção "2b. O que mudou desde a última coleta", instruindo a consultar `get_structural_changes` (§16.12/GR-14) e `get_client_events` (item 2 acima) antes de escrever o diagnóstico por área — isto é convenção de fluxo (comportamento do agente compondo prosa), não uma função Python; não há "texto gerado" para testar automaticamente.

**Critério para priorizar:** feito — os 3 itens fechados. Item 1 é aditivo e de baixo risco (não muda comportamento de check calibrado); item 2 já testado contra o banco real; item 3 é só convenção documentada.

## 16.12 Guardrails novos compatíveis com nível 1-4

**[ATUALIZADO — 2026-08-03]** A versão anterior desta seção mapeava só 4 dos 20 guardrails (GR-07/10/12/20) e tratava o resto como "já coberto pelo CLAUDE.md" sem apontar onde — auditoria específica (pedida pelo operador) achou que essa alegação genérica não tinha registro individual em lugar nenhum. Tabela completa, GR-01 a GR-20:

| ID | Guardrail (resumo) | Onde vive no Sentinela | Status |
|---|---|---|---|
| GR-01 | Dados antes de afirmação | `CLAUDE.md` regra 3 | Implementado (pré-existente) |
| GR-02 | Proibido inventar métricas | `CLAUDE.md` regra 3 (mesma regra — "nunca de memória") | Implementado (pré-existente) |
| GR-03 | Hipótese ≠ Fato | `CLAUDE.md` regra 4 (`epistemic_status`) + `epistemic_status` em `checklists/skills/*` | Implementado (pré-existente) |
| GR-04 | Citar fonte e nível de confiança | `CLAUDE.md` regra 3 + campo `fonte_dado` em toda regra de `checklists/skills/` | Implementado (pré-existente) |
| GR-05 | Proibido extrapolar além da amostra | `significance.py` (`min_conversions_per_arm`, anti-peeking) + `gates` de `auditoria_v1.yaml` | Implementado — §16.6 |
| GR-06 | Isolamento de contexto por projeto | `CLAUDE.md` regra 6 (RLS + `SCOPE_VIOLATION`) — isolamento é por `client_id`, não por "projeto" (ver §16.15, sem hierarquia de projeto) | Implementado (pré-existente), com nota de escopo |
| GR-07 | Correlação ≠ causação | `Docs/04` §4.1b item 1, ligado a `significance.py` | Implementado — §16.6/§16.12 |
| GR-08 | Uma variável por vez | Doc 16 §16.6 item 4 — `save_recommendation` retorna `concurrent_warning` via `get_open_recommendations_for_entity` | Implementado — §16.6 (2026-08-03) |
| GR-09 | Diagnóstico de gargalo antes de ação | `funil_diagnostico_v1.yaml` + `CLAUDE.md` fluxo (tracking primeiro, Etapa 0 §16.10) | Implementado |
| GR-10 | Reconciliação obrigatória | `Docs/04` §4.1b item 2 | Implementado |
| GR-11 | Fadiga de criativo vs. saturação de público | `combine_fatigue_vs_saturation`, §16.9 item 1 | Implementado |
| GR-12 | Break-even sempre presente | `Docs/04` §4.1b item 3, ligado a `economics.py` | Implementado |
| GR-13 | Governança por impacto (execução automática) | — | **Excluído** — §16.16, contradiz `CLAUDE.md` regra 1 |
| GR-14 | Changelog versionado e reversível | `get_structural_changes` (tool B4) + `decisions` append-only | Implementado **parcial** — visibilidade do que mudou na conta, nunca rollback real (o agente não escreve na Meta) |
| GR-15 | Bloqueio de ação sem QA | Reinterpretado como Etapa 0 (§16.10) — Sentinela não lança campanha, não há "ação" para bloquear no sentido original | Implementado, com reinterpretação |
| GR-16 | Proibido compartilhar dado entre clientes | `CLAUDE.md` regra 6 + `get_benchmarks` (piso `n≥5`, anonimizado) | Implementado (pré-existente) |
| GR-17 | LGPD — sem dado pessoal no contexto | `CLAUDE.md` regra 2 + `Docs/07` §7.4 | Implementado (pré-existente) |
| GR-18 | Confiança declarada e auditável | Migration `005`: `confidence` (nullable, `alto|medio|baixo`) em `diagnoses` e `recommendations`, via `save_diagnosis`/`save_recommendation` | Implementado — §16.6 (2026-08-03) |
| GR-19 | Evento externo anotado | Doc 16 §16.11 item 2 (`client_events`, migration `006`) | Implementado — §16.11 (2026-08-03) |
| GR-20 | Saturação declarada, não esticada | `Docs/04` §4.1b item 4, ligado a §16.9 | Implementado |

**Critério para priorizar:** feito — os 20 guardrails mapeados, e os 3 que estavam pendentes (GR-08, GR-18, GR-19) fechados nesta rodada. Nenhum guardrail deste documento segue sem implementação ou exclusão justificada.

## 16.14 Roadmap cruzado: especificação de origem vs. roadmap do Sentinela

**[REGISTRADO — 2026-08-03]** A especificação externa (`especificacao_agente_performance.html`) tem seu próprio roadmap de 5 fases (§37/38 do documento), nunca cruzado com o roadmap já existente do Sentinela (`Docs/00-visao-geral.md` §0.3). São frameworks diferentes — não fundir, só mapear onde se sobrepõem:

| Fase da spec de origem | Entrega da spec | Fase equivalente do Sentinela | Observação |
|---|---|---|---|
| 1 — Fundação & Ingestão de Dados | Data warehouse, connectors, hierarquia, isolamento | Fase 1 — MVP (`Docs/00-19`) | Sentinela já tem isso via `entity_snapshots`/`metrics_daily` + RLS — não é um passo futuro, é o que já existe |
| 2 — Diagnóstico & Reporting | Anomalias, reconciliação, painéis | Fase 1 — MVP (checklist + dashboard) | Idem — `anomalies.py`/`reconcile.py`/dashboard já cobrem isso dentro do MVP, não é uma fase 2 separada no Sentinela |
| 3 — Recomendação & Banco de Testes | Motor de recomendação, experimentos, taxonomia | Fase 1 — MVP + Doc 16 §16.5-16.14 | `save_recommendation`, `learnings`, `significance.py`, `taxonomy.py` — também já dentro do que o Sentinela chama de Fase 1/extensibilidade, não uma fase posterior |
| 4 — Execução Assistida & Setup Rápido | Templates, QA, bandit de criativos | **Não mapeia diretamente** — Sentinela nunca cria/lança campanha (não tem "setup"); o equivalente mais próximo é Nível 4 (`Docs/13`, alteração assistida: preparar mudança para aprovação, sempre em `PAUSED`) | Sentinela nível 4 é mais restrito: só prepara texto/estrutura para aprovação, nunca cria de fato mesmo pausado, nesta fase |
| 5 — Autonomia com Governança | Execução automática de baixo impacto | Fase 4/5 do Sentinela (`Docs/14`/`Docs/15`, Níveis 5) | Ambos preveem eventual execução autônoma de baixo risco — mas o Sentinela exige gates de operação real (Docs/14 §14.8: 4 semanas sem incidente; Docs/15 §15.2: ≥10 aprovações históricas) antes de cada avanço, não é "fase de implementação" só |

**Leitura consolidada:** as fases 1-3 da spec de origem já estão dentro do que o Sentinela chama de "MVP" (Fase 1) — não representam trabalho novo por si só, e sim o pacote inteiro dos docs 01-11 + as extensões §16.5-16.14. As fases 4-5 da spec de origem mapeiam para os Níveis 4-5 do Sentinela (`Docs/13-15`), que têm gates de segurança mais rígidos (aprovação por item, tetos financeiros, `PAUSED` obrigatório) do que a spec de origem descreve — o Sentinela não adota o critério de "impacto baixo = automático" sem primeiro passar pelos gates de operação real já documentados.

## 16.15 Decisão registrada: sem hierarquia Cliente→Projeto

**[DECISÃO — 2026-08-03, não implementar]** A especificação de origem (§4 da Parte II) descreve uma hierarquia Agência→Cliente→**Projeto**→Campanha, em que cada projeto é uma unidade autônoma com produto/nicho/geo/persona/verba/objetivo próprios — um cliente pode ter vários projetos. O Sentinela **não implementa esse nível de "projeto"**: os campos de meta/margem da migration 003 (§16.5) vivem direto em `clients`, assumindo 1 cliente = 1 contexto de objetivo/economia.

**Por que não implementar agora:**
1. A hierarquia de projeto na spec de origem existe **em função do SaaS multiagência** (isolar contexto entre projetos do mesmo cliente, dentro de uma plataforma que atende várias agências) — exatamente o que foi cortado por decisão explícita do operador (2026-08-02). Sem o SaaS multiusuário, a motivação original do nível "projeto" enfraquece.
2. Estado real hoje (`Docs/19` §2.7): 2 clientes cadastrados (`acme` demonstração, `brazilleads` real), cada um com um objetivo principal. Não há nenhum caso concreto de um cliente com múltiplos projetos simultâneos rodando no Sentinela.
3. Implementar a hierarquia agora seria abstração prematura — o `CLAUDE.md` (seção de convenções, espírito geral do projeto) desencoraja exatamente isso: "não desenhar para requisito hipotético futuro". Adicionar `client_projects` (tabela nova, RLS, migration, isolamento, e reescrever `metrica_primaria`/`margem_liquida_pct`/etc. de `clients` para `client_projects`) é mudança grande para nenhuma demanda nomeada.

**Condição de reavaliação:** cliente real com mais de um objetivo/produto/funil simultâneo, disputando os mesmos campos de `clients` (ex.: `margem_liquida_pct` diferente por produto do mesmo cliente) — aí a migration 003 precisaria migrar de `clients` para uma tabela `client_projects`, com o próprio `client_id` virando o nível de agrupamento acima. Mesmo critério de "demanda nomeada, não especulação" usado no resto deste documento (§16.1, §16.2).

## 16.16 Fora de escopo (mesmo após o corte de SaaS/CRM/execução)

- **SaaS multiusuário/multiagência** — fora por decisão explícita do operador (2026-08-02).
- **CRM/WhatsApp** — já tratado em §16.2; critério de priorização é cliente nomeado com CRM concreto.
- **Microsoft Clarity** — não pedido; ficaria como integração nova (heatmap/rage click), mesmo status "especulativo" de `checklists/skills/google_ads_specifics_v1.yaml` até haver demanda nomeada.
- **Execução automática real na conta** (GR-13 da especificação de origem, "Fase 5") — contradiz `CLAUDE.md` regra 1 (guard-rail G1, `MetaReadOnlyClient` não tem cliente HTTP capaz de escrever). Nada neste documento reabre essa decisão.
- **Teste de incrementalidade real com holdout geográfico** — exigiria criar grupos de controle na conta, ou seja, execução; a aproximação de ROAS marginal (§16.9) é o substituto compatível com nível 1-4.
