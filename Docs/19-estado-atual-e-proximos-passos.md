# 19 — Estado Atual do Projeto e Próximos Passos

> **v2 — revisado em 2026-08-01**, incorporando uma revisão crítica externa da v1
> deste documento. A v1 misturava estado comprovado com interpretação, e superestimava
> a maturidade operacional do MVP em uma frase do resumo executivo mesmo quando o
> corpo do próprio documento já mostrava o contrário. Esta versão corrige isso,
> reclassifica prioridades por risco (não só "alta/média/baixa" soltas), e remove
> identificadores reais do texto versionado (movidos para `Docs/local/ambiente-real.md`,
> gitignorado — ver nota de segurança na seção 8).
>
> Diferente dos docs 00-18 (especificação do que o sistema *deveria* ser), este
> documento registra o que *foi de fato construído, testado e validado*. Todo número
> foi conferido rodando o código real nesta sessão — incluindo nesta revisão, que
> reverificou várias afirmações da v1 em vez de só reformulá-las.

---

## 1. Resumo executivo — sem inflar

> **A implementação técnica planejada para o MVP está majoritariamente concluída e a
> suíte automatizada (113/113) está íntegra. O MVP ainda não está validado
> operacionalmente**: faltam auditorias completas em contas reais comparadas com
> julgamento humano (doc 08, Semana 5), a integração GA4 nunca foi exercitada contra
> uma propriedade real, e um cliente real cadastrado tem duas configurações não
> confirmadas (`primary_event`, `target_cpa`) que já se provaram capazes de mascarar
> achados silenciosamente.

| Dimensão | Estado | Evidência |
|---|---|---|
| Implementação técnica (docs 01-11) | Concluída | 19 ferramentas MCP, 15 checks com handler mecânico + 2 processuais, dashboard com 13 rotas |
| Testes automatizados | 113/113 passando | seção 3 desagrega por arquivo |
| Integração Meta — autenticação | Validada | token real, G2 confirma escopo `ads_read` |
| Integração Meta — leitura de dados | Validada parcialmente | 1 conta real (Brazilleads), coleta funcionando após correção de bug (seção 5) |
| Integração GA4 — autenticação | Validada | service account autentica, obtém token do Google |
| Integração GA4 — leitura de dados | **Não validada** | nenhuma chamada `runReport` real ainda; falta Property ID |
| Validação operacional (Semana 5, doc 08) | **Não iniciada** | zero auditorias comparadas com analista humano |
| Prontidão para uso com cliente real | Condicional | ver seção 6 (pendências) antes de confiar em diagnósticos de conversão/CPA |

Esta distinção (implementação vs. validação) é o eixo do documento inteiro — toda
seção abaixo respeita ela.

---

## 2. O que está pronto (verificado nesta sessão)

### 2.1 Infraestrutura

- **PostgreSQL 18** local (Laragon), banco `sentinela`, `pg_hba.conf` em modo `trust`.
  **Verificado nesta revisão** (não só assumido): `netstat` confirma que o Postgres
  escuta **somente** em `127.0.0.1`/`::1`, nunca em `0.0.0.0` — o risco teórico de
  `trust` (qualquer processo local autentica sem senha) é real, mas limitado à própria
  máquina, sem exposição de rede. É a mesma decisão documentada em doc 07 §7.4
  (ambiente local, operador único); não estou reabrindo essa ADR sem gatilho novo, só
  confirmando que a premissa dela (bind local) continua verdadeira.
  Diretório de dados (`C:\laragon\data\pgsql`) é fisicamente separado de onde o
  instalador guarda o binário (`C:\laragon\bin\pgsql`) — uma reextração do zip do
  binário não deveria, em princípio, apagar os dados. A causa raiz do incidente da
  seção 5 (bug #3) **continua não confirmada**; ver seção 6.4.
- Roles `sentinela_mcp` (sujeito a RLS) e `sentinela_dashboard` (`BYPASSRLS`, só
  `SELECT`) — grants conferidos, batendo com doc 03 §3.3. `BYPASSRLS` no dashboard é
  decisão deliberada e documentada (doc 03 §3.3, doc 11 §11.5: "o dashboard existe
  para o operador ver TODOS os clientes por design"), não uma omissão — mas ver seção
  5.2 sobre a lacuna de teste que isso implica.
- Migrations `001_init.sql` e `002_ga4.sql` aplicadas.
- `.env` com credenciais reais configuradas e validadas (detalhes sensíveis em
  `Docs/local/ambiente-real.md`, não aqui).

### 2.2 Servidor MCP — 19 ferramentas registradas

**Grupo A:** `set_active_client`, `list_clients`, `get_account_overview`,
`get_campaigns`, `get_adsets`, `get_ads`, `get_creatives`, `get_audiences`.
**Grupo B:** `get_insights`, `snapshot_account`, `get_metrics_series`.
**Grupo C:** `save_diagnosis`, `save_recommendation`, `log_decision`, `log_execution`,
`save_learning`, `query_history`, `get_benchmarks`.
**GA4:** `get_ga4_report`.

**Matriz de maturidade por ferramenta** (a revisão externa apontou, corretamente, que
"registrada via introspecção" não é o mesmo que "funcionalmente validada" — abaixo,
o que cada ferramenta realmente passou nesta sessão):

| Ferramenta | Registrada | Testada (unit/integration) | Exercitada ao vivo |
|---|:-:|:-:|:-:|
| `set_active_client`, `list_clients` | Sim | Indireta (fixtures) | Sim (Brazilleads, acme) |
| `get_campaigns`, `get_adsets`, `get_ads`, `get_creatives` | Sim | Indireta | Sim (Brazilleads) |
| `get_account_overview` | Sim | Não | Sim (falhou 1×, corrigido, sim) |
| `get_audiences` | Sim | Não | **Não** |
| `get_insights`, `snapshot_account` | Sim | Indireta | Sim (Brazilleads, 2×, bug corrigido no meio) |
| `get_metrics_series` | Sim | Não direta | Sim |
| `save_diagnosis`, `save_recommendation`, `log_decision`, `log_execution`, `save_learning` | Sim | Sim (validação C1-C5) | Sim (seed sintético do `acme`) |
| `query_history` | Sim | Indireta | Sim |
| `get_benchmarks` | Sim | Sim (via `get_benchmarks_agg` direto) | **Não via ferramenta MCP em si** |
| `get_ga4_report` | Sim | Não | **Não** — só a autenticação do `Ga4Client` foi validada, nunca a ferramenta completa |

`get_audiences` e `get_ga4_report` nunca foram chamadas nem uma vez nesta sessão —
registrar isso explicitamente, porque "19 ferramentas" sozinho não comunica isso.

### 2.3 Guard-rails (doc 07 §7.3)

G1 (GET-only), G2 (boot recusa `ads_management` — testado com mock **e** validado ao
vivo com o token real), G3 (nenhuma ferramenta de escrita existe), G4 (regra no
`CLAUDE.md`), G5 (`tool_logs`).

### 2.4 Checklist de auditoria — `checklists/auditoria_v1.yaml`

**17 checks ativos no total** (correção frente à v1 deste documento, que dizia "15" e
estava contando errado): **15 com avaliação mecânica implementada** (`analysis/anomalies.py`
+ `analysis/reconcile.py`) e **2 processuais** (SYN-01, SYN-02), que por desenho não
geram diagnóstico — mas isso não significa "sem verificação". Mecanismo de cada um,
verificado no código nesta revisão:

| Check | Tipo | Mecanismo real | Garantia | Testado? |
|---|---|---|---|---|
| SYN-01 (consultar histórico antes de recomendar) | Processo | Instrução em `prompts/auditoria.md`, etapa 7 | **Comportamental** — nada no código impede o agente de pular essa etapa | Não (não é code-enforceable no desenho atual) |
| SYN-02 (recomendação sempre ancorada em diagnóstico) | Processo | `db/queries.py::write_save_recommendation` levanta `ValueError` se `diagnosis_ids` vier vazio | **Código** — impossível gravar recomendação órfã | Sim, `test_registry_validation.py::test_save_recommendation_rejects_empty_diagnosis_ids` |

Diferença importante: SYN-02 é uma garantia de código, testada; SYN-01 é só
disciplina de prompt. Se isso for um risco aceitável para o estágio atual (é —
single-operator, doc00 mesmo prioriza não especular garantias antes de precisar
delas) tudo bem, mas o documento não devia deixar isso implícito.

Mapa completo `check_id → handler` em `analysis/anomalies.py::CHECK_HANDLERS`, travado
por `tests/unit/test_checklist_coverage.py`.

### 2.5 Dashboard — 13 rotas GET

Todas resolvem `client_id` a partir do `slug` da URL e passam explicitamente para
cada consulta (`src/dashboard/routers/clients.py`) — **conferido linha a linha nesta
revisão**, não assumido: não existe rota que aceite um identificador de outro cliente
sem primeiro resolver e filtrar pelo `client_id` do slug corrente. Isso significa que
o cenário de vazamento hipotético que a revisão externa descreveu (`SELECT * FROM
diagnoses WHERE audit_run_id = :x` sem checar `client_id`) **não existe no código
atual** — a query real (`get_audit_detail`) sempre filtra por `client_id AND
audit_run_id` juntos.

**O que é real, e a revisão externa acertou:** não existe um teste automatizado que
prove isso — hoje é garantia de código não testada, dependente de `BYPASSRLS` +
disciplina de sempre passar `client_id`. Uma mudança futura descuidada numa rota nova
poderia quebrar isso sem que a suíte percebesse. Ver backlog, seção 5.2.

Jinja2 com autoescape habilitado (`templates.env.autoescape` confirmado nesta revisão)
— XSS via variável de template mitigado por padrão do framework, não configuração
nossa.

### 2.6 Prompts — `prompts/auditoria.md`, `relatorio_template.md`, `copywriting.md`

Sem mudança desde a v1 deste documento.

### 2.7 Suíte de testes — 135 testes, 135 passando

Eram 113 na v1 deste documento. +7 numa revisão intermediária (bugs #5/#6/#8), +4
(`test_backup_db.py`), +7 (`test_dashboard_isolation.py`), +4 (redação de segredos
ampliada). Ver ressalva sobre o que "135 passando" cobre e não cobre na seção 4 —
ela permanece válida para o que não foi tocado nesta rodada (ex.: `get_ga4_report`
segue sem nenhuma execução, ciclo completo diagnóstico→execução ainda não é
testado ponta a ponta).

---

## 3. Bugs reais encontrados e corrigidos — com status de regressão

Reformulação frente à v1: a afirmação "nenhum bug teria aparecido só com testes
sintéticos" era imprecisa (a revisão externa apontou corretamente que vários
poderiam, em tese, ter sido pegos por um teste mais específico). A formulação correta:
**nenhum destes bugs foi pego pela suíte existente na época** — eles apareceram
rodando o sistema de verdade (banco real, API real), e a maioria agora tem teste de
regressão; alguns ainda não, listados explicitamente como tal.

| # | Bug | Causa raiz | Correção | Teste de regressão |
|---|---|---|---|---|
| 1 | `get_benchmarks_agg`: `DatatypeMismatch` | `RETURNS TABLE(...numeric)` vs. `percentile_cont()` (`double precision`) | Cast explícito, migration + banco vivo | **Sim** — `test_isolation.py::test_get_benchmarks_agg_accepts_balanced_group_and_hides_client_id` |
| 2 | `click_session_ratio` invertido | `clicks_meta/sessions_ga4` em vez de `sessions_ga4/clicks_meta` (doc 05 §5.3) | Fórmula corrigida | **Sim** — `test_reconcile.py::test_reconcile_campaign_click_session_ratio_low_flags_trk04_candidato` |
| 3 | Cluster Postgres reinicializado do zero | **Não confirmada** (suspeita: reextração de binário pelo Laragon; diretórios são fisicamente separados, então essa suspeita é fraca — ver seção 6.4) | Reconstrução manual; runbook em `README.md` §2.2b | N/A (incidente de ambiente, não bug de código) |
| 4 | Fixture de teste tentava `DELETE` em `decisions` (append-only) | Teardown não previa a própria trigger que o teste valida | `ALTER TABLE ... DISABLE/ENABLE TRIGGER` só no teardown | N/A (o teste em si é a validação) |
| 5 | Granularidade de métricas colapsada (todas as campanhas → 1 linha por data) | `FIELDS_INSIGHTS` não pedia `campaign_id`/`adset_id`/`ad_id`; Graph API não inclui de graça | `FIELDS_INSIGHTS` pede os 3 ids; `snapshot_account` coleta os 3 níveis; fallback perigoso removido (pula linha + avisa, nunca corrompe) | **Sim** (adicionado em 2026-08-01) — `test_snapshot_account_granularity.py` (2 testes, mock de rede + Postgres real) |
| 6 | `get_account_overview` falhava sempre | `FIELDS_ACCOUNT` pedia `business`, exige `business_management` (permissão que o token não tem por escolha) | Campo removido (não usado em lugar nenhum) | **Sim** (adicionado em 2026-08-01) — `test_endpoints.py` (2 testes) |
| 7 | `primary_event` mal configurado passava despercebido | Default `"purchase"` do `seed.py`, conta real é de geração de leads | `check_primary_event_coverage()` avisa se spend>0 e zero match | **Sim** — `test_normalize.py::test_check_primary_event_coverage_*` (3 testes) |
| 8 | Modo interativo do `seed.py` inacessível | `--primary-event` tem default truthy, quebrava a detecção de "zero argumentos" | `len(sys.argv) == 1` em vez de `any(vars(args).values())` | **Sim** (adicionado em 2026-08-01) — `test_seed_cli_mode.py` (3 testes) |

**Nenhum destes bugs tem commit individual** — todos foram corrigidos antes do
commit inicial (`e097442`) deste repositório, que já nasceu com as correções
aplicadas. Não há granularidade de commit por bug para linkar aqui. **Atualização:**
os 3 testes de regressão que faltavam (bugs #5, #6, #8) foram escritos depois do
commit inicial — ainda não commitados (ver seção 5.1, itens 3/4/9, agora concluídos).

---

## 4. Sobre "113/113 passando" — o que isso cobre e o que não cobre

A revisão externa está certa em um ponto específico: contagem de teste não é sinônimo
de robustez, e vale ser explícito sobre onde a cobertura é rasa.

**Bem coberto:** validação de schema/ranges das ferramentas de registro (C1-C5),
motor de anomalia genérico, os 15 handlers de check (positivo/negativo cada), RLS por
tabela, trigger append-only, upsert idempotente, guard-rails G1/G2, drift YAML↔handler.

**Coberto de forma rasa ou ausente:**
- Dashboard: 3 testes para 13 rotas — cobrem "sem rota de escrita" e "role sem grant
  de escrita", não isolamento de leitura entre clientes (mesmo não havendo bug
  conhecido hoje, ver seção 2.5).
- `snapshot_account` fluxo completo (3 níveis, paginação, resposta parcial, id
  ausente): validado ao vivo, sem teste automatizado com mock — é exatamente onde o
  bug #5 apareceu, e continuaria a aparecer de novo sem esse teste se alguém alterar
  `FIELDS_INSIGHTS` ou a lógica de coleta no futuro.
- `get_ga4_report`: zero cobertura de execução (nem teste, nem uso ao vivo).
- Ciclo completo diagnóstico→recomendação→decisão→execução→reavaliação: coberto em
  pedaços (cada ferramenta isolada), nunca como fluxo ponta a ponta automatizado.
- Contrato de campos por endpoint da Meta (o que `FIELDS_*` pode pedir com só
  `ads_read`) — os bugs #5 e #6 são exatamente disso, e não há smoke test dedicado a
  isso ainda (só o `scripts/smoke_readonly.py`, que valida guard-rails/permissão/versão,
  não o *conteúdo* de cada `fields=`).

---

## 5. O que deverá ser desenvolvido, melhorado ou otimizado

Reclassificado por **risco real** (impacto × probabilidade × se já aconteceu), não
só "alta/média/baixa" soltas como na v1.

### 5.0 P0 — crítico, fazer antes de continuar operando

1. ~~**Backup do PostgreSQL.**~~ — **concluído 2026-08-01**: `scripts/backup_db.py`
   (`pg_dump -Fc`, retenção automática dos 14 mais recentes, `backups/` gitignorado).
   Restauração **testada de verdade** (não só documentada): dump restaurado num banco
   temporário separado, dados conferidos linha a linha, banco temporário removido.
   Uso documentado em `README.md` §4.5. **Falta só o agendamento** (Task Scheduler
   ou execução manual periódica) — isso é configuração do operador, não código;
   o script já funciona sob demanda a qualquer momento.
2. **Confirmar `primary_event`/`target_cpa` da Brazilleads** antes de qualquer
   diagnóstico de conversão/CPA para esse cliente (pendência operacional, seção 6.1)
   — não é urgente por si, mas é pré-requisito de qualquer auditoria real seguinte.

### 5.1 P1 — antes de considerar o MVP tecnicamente endurecido

3. ~~Teste de regressão para o bug #5 (colapso de granularidade)~~ — **concluído
   2026-08-01**, `test_snapshot_account_granularity.py`.
4. ~~Teste de regressão para o bug #6 (`FIELDS_ACCOUNT`/permissão)~~ — **concluído
   2026-08-01**, `test_endpoints.py`.
5. ~~Smoke test de contrato por endpoint~~ — **concluído 2026-08-01**:
   `scripts/smoke_readonly.py` ganhou uma seção que testa todo `FIELDS_*` (conta,
   campanhas, adsets, ads, criativos, audiências, insights) contra uma conta real,
   descobrindo o `ad_account_id` dinamicamente via `/me/adaccounts` (nunca hardcoda
   um id real no script). **Ao rodar pela primeira vez, achou um problema novo e
   sério — ver nota "🔴 Achado crítico" logo abaixo desta lista.**
6. ~~Testes de isolamento por cliente nas rotas do dashboard~~ — **concluído
   2026-08-01**: `test_dashboard_isolation.py` (7 testes) — semeia 2 clientes com
   dados marcados distintamente, bate em cada rota via `TestClient` do FastAPI (app
   real, role `sentinela_dashboard` real) e prova que o marcador do cliente B nunca
   aparece na página do cliente A. Inclui o cenário exato que a revisão externa
   citou como hipotético (slug de um cliente + `audit_run_id` de outro) — confirmado
   que retorna vazio, não dado de outro cliente.
7. **Validar `get_ga4_report` contra uma propriedade GA4 real** — depende só do
   Property ID (pendência do operador, seção 6.2), não de código novo.
8. **`test_checklist_regression.py`** (doc 09 §9.3) — ainda depende de fixtures reais
   da Semana 5; estrutura já desenhada no doc, falta o dado real para congelar.

> ## 🔴 Achado crítico, 2026-08-01 (tarde) — token Meta bloqueado pela própria API
>
> Rodando o smoke test de contrato do item 5 pela primeira vez, **toda chamada à
> Graph API passou a retornar `(#200) API access blocked`** — não é erro de
> permissão de campo, não é rate limit, é a Meta recusando acesso no nível da
> conta/app/token. O mesmo token funcionava mais cedo no mesmo dia (rodou
> `snapshot_account` real com sucesso). **Isto não tem solução por código** — exige
> checar, no Business Manager / App Dashboard da Meta (`Docs/local/ambiente-real.md`
> tem os IDs): alertas de segurança/política na conta, status de revisão do app,
> status do System User, e possíveis e-mails da Meta sobre restrição de acesso.
> Adicionado como pendência do operador, seção 6.6.

### 5.2 P2 — robustez desejável, sem urgência no estágio atual (1 cliente, 1 operador)

9. ~~Teste automatizado do modo interativo do `seed.py` (bug #8)~~ — **concluído
   2026-08-01**, `test_seed_cli_mode.py`.
10. ~~Redação de segredos em `tool_logs` mais ampla que `token|secret|credential`~~ —
    **concluído 2026-08-01**: denylist ampliada (`authorization`, `api_key`,
    `access_key`, `password`, `passwd`, `cookie`, `session_id`, `bearer`), redação
    agora recursiva (dict/list aninhados), e redação por *valor* (Bearer token ou
    JWT dentro de um campo de nome inocuo, ex. `notes`) — 4 testes novos.
11. ~~Rastreamento de expiração de credencial~~ — **concluído 2026-08-01** (código):
    `scripts/smoke_readonly.py` agora consulta `/debug_token` e reporta dias restantes
    até a expiração (FAIL se ≤3 dias, aviso se ≤14). **Não verificado ao vivo ainda**
    — a API está bloqueada (ver achado crítico acima), então esta checagem em si
    nunca rodou com sucesso; vai validar sozinha assim que o bloqueio for resolvido.
12. Entidade formal `audit_runs` (tabela dedicada, em vez de `audit_run_id` solto
    entre `diagnoses`/`recommendations`) — ideia razoável da revisão externa, útil
    quando o volume de auditorias crescer; hoje, com uma auditoria real ainda nem
    concluída, é adiantar estrutura para um problema que ainda não existe (doc 00
    §0.4: não construir por especulação).
13. Versionamento de commit/prompt/checklist/modelo por `audit_run` — mesma lógica do
    item 12: correto em tese, prematuro em volume atual.

### 5.3 Horizonte — só com demanda nomeada (doc 16/18, sem mudança de critério)

- Google Ads (doc 16 §16.1) — zero código, credencial é processo separado.
- Modelo de conversão por campanha (`conversion_definitions`) e `target_cpa`
  hierárquico por campanha/conta — ideias razoáveis da revisão externa, mas
  especulativas: não sabemos ainda se algum cliente real precisa disso. Registrar
  aqui para não perder a ideia, não implementar sem um caso concreto que precise
  (mesmo critério que o doc 16 já aplica a Google Ads/CRM).
- CRM, Ad Library — sem mudança frente aos docs 16/18.

---

## 6. Pendências que só o operador resolve

### 6.1 Cliente Brazilleads (auditoria real pausada aqui)

1. Evento de conversão real configurado no Pixel/CAPI.
2. CPA-alvo, se houver.
3. Conta 100% pausada — esperado ou novidade?

**O que a conta Brazilleads prova e não prova**, para não superestimar essa validação:
prova conexão, paginação básica, persistência, granularidade correta (após a correção
do bug #5), ausência de escrita. **Não prova** nada sobre a qualidade dos checks de
anomalia/CPA/ROAS/fadiga/aprendizagem (a conta está pausada e sem volume de
conversão suficiente para exercitar esses checks de verdade), nem reconciliação
Meta×GA4, nem qualidade de recomendação.

### 6.2 GA4

Property ID de uma propriedade com a service account já concedida como Leitor
(e-mail em `Docs/local/ambiente-real.md`).

### 6.3 Google Ads

Decisão de priorizar ou não (seção 5.3).

### 6.4 Investigar a causa do reset do cluster Postgres (bug #3) — segundo incidente confirmado

**Atualização 2026-08-01, mesmo dia:** o Postgres caiu uma segunda vez, desta vez com
causa raiz visível no log (`postgres.log`): um background worker ("logical
replication launcher") morreu por uma exceção do Windows (`0x40010004`), o que
disparou reinicialização de todos os processos do servidor — e o próprio processo de
startup falhou em seguida (`0xC000026B`), deixando o banco totalmente desligado até
religar manualmente. **Desta vez os dados sobreviveram** (diferente do primeiro
incidente, que apagou banco e roles por completo) — foi só o serviço cair e voltar,
não uma reinicialização do cluster.

Isso é evidência concreta, não mais só suspeita: o ambiente Postgres neste Windows/
Laragon tem instabilidade real e recorrente (2 incidentes na mesma sessão de
desenvolvimento). Não é urgente diagnosticar a causa exata agora (mitigado pelo
runbook de reconstrução + o backup do item P0 #1, que se torna ainda mais prioritário
com essa segunda ocorrência), mas reforça que backup não é precaução teórica — é
proteção contra algo que já aconteceu duas vezes.

### 6.5 Cliente `acme` (demonstração sintética)

Sem mudança — remover ou manter é indiferente tecnicamente.

### 6.6 🔴 Token Meta bloqueado — "API access blocked" (novo, 2026-08-01)

Ver achado crítico na seção 5.1. Checar no Business Manager/App Dashboard da Meta:
alertas de segurança/política, status de revisão do app, status do System User,
e-mails recentes da Meta sobre restrição de acesso. Sem isso resolvido, nenhuma
ferramenta de leitura Meta funciona — inclusive a auditoria da Brazilleads fica
bloqueada mesmo depois de resolver a pendência 6.1.

---

## 7. Protocolo de validação (Semana 5, doc 08) — refinamentos sugeridos pela revisão

Doc 08 já define: 3 contas reais de perfis distintos, comparação cega item a item
(`correto-relevante | correto-irrelevante | incorreto | duplicado`, mais `omissão`
para o que o analista achar e o agente não). Isso **já existe** na especificação —
a revisão externa não estava certa em dizer que não há rubrica nenhuma, mas ela tem
razão que a rubrica do doc08 é mais rasa que poderia ser. Refinamentos a considerar
na hora de rodar a Semana 5 de verdade (não uma reescrita do protocolo agora, só uma
nota para quando chegar a hora):
- Diversidade mínima de perfil por conta (ex.: geração de leads baixo volume,
  e-commerce com receita real, conta com volume suficiente para anomalia/fadiga
  dispararem de verdade) — 3 contas aleatórias podem não cobrir isso.
- Separar "achado factual" de "qualidade da evidência" de "recomendação acionável"
  como dimensões distintas de julgamento, em vez de um único veredito por achado.

---

## 8. Nota de segurança sobre este documento e o repositório Git

A v1 deste documento continha identificadores reais (ID de App Meta, de Business
Manager, de System User, de conta de anúncios, e-mail de service account, prazo de
expiração de token) e **já foi commitada e publicada** em
`https://github.com/casteleti/sentinela` antes desta revisão existir (commit
`e097442`). Esta v2 remove esses identificadores do texto versionado (movidos para
`Docs/local/ambiente-real.md`, agora gitignorado) — **mas isso só protege daqui pra
frente.** O histórico do Git já publicado no GitHub continua com os valores antigos
até que:
(a) o repositório seja mantido privado (mitiga exposição a terceiros, não apaga o
histórico), ou
(b) o histórico seja reescrito (`git filter-repo`/BFG + force-push) — operação
destrutiva, que só deve ser feita com confirmação explícita, e que reescreve o SHA de
todo commit posterior.
Nenhum dos itens acima foi executado — é uma decisão do operador, não algo que devo
resolver sozinho. Nenhum dos identificadores expostos é, isoladamente, uma credencial
completa (o token em si nunca foi escrito em nenhum arquivo versionado), mas
IDs facilitam reconhecimento/enumeração e não deveriam estar públicos sem necessidade.

---

## 9. Como usar este documento — hierarquia de confiança

Refinamento frente à v1 (que dizia só "confie no código" sem nuance — a revisão
externa apontou, corretamente, que código também erra, como os 8 bugs da seção 3
provam). Ordem de confiança ao encontrar uma divergência:

1. **Comportamento observado rodando o sistema de verdade** (teste passando, ou
   chamada real feita e conferida) — a evidência mais forte que existe.
2. **Código atual** — mais confiável que qualquer documento, mas não infalível
   (seção 3 é a prova disso).
3. **Migrations e schema** — fonte de verdade estrutural do banco.
4. **`CLAUDE.md`** — regras vigentes de comportamento.
5. **Docs 00-18** — especificação original, pode estar desatualizada frente ao que
   foi implementado de fato.
6. **Este documento** — snapshot, envelhece a partir do momento em que é escrito.

Divergência crítica entre níveis (ex.: código faz algo que contradiz uma regra
inviolável do `CLAUDE.md`) não deve ser resolvida escolhendo automaticamente o nível
mais alto da lista — é motivo de parar e reconciliar com o operador, não de
prosseguir silenciosamente.
