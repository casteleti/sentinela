# 19 — Estado Atual do Projeto e Próximos Passos

> **Documento de contexto, gerado em 2026-08-01.** Diferente dos docs 00-18 (especificação
> do que o sistema *deveria* ser), este documento registra o que *foi de fato construído*,
> testado e validado nesta sessão de desenvolvimento — incluindo desvios encontrados entre
> a especificação e a implementação real, bugs corrigidos, e o que ainda falta. Todo número
> aqui foi conferido rodando o código de verdade nesta mesma sessão, não é estimativa.
>
> **Propósito:** dar a qualquer sessão futura (humana ou Claude Code) uma fotografia precisa
> de onde o projeto está, sem precisar reconstruir esse entendimento lendo a conversa inteira.
> Use junto com `CLAUDE.md` (regras vigentes) e os docs 00-18 (especificação original).

---

## 1. Resumo executivo

O MVP (Níveis 1-3, docs 01-10) está **funcionalmente completo e testado**: banco, RLS,
19 ferramentas MCP, guard-rails, checklist de auditoria com os 15 checks mecânicos
implementados, dashboard com as 13 rotas do doc 11, prompts de orquestração. **113/113
testes automatizados passam.** As credenciais reais da Meta e do GA4 estão configuradas e
validadas nesta máquina — inclusive já rodou uma coleta real (`snapshot_account`) contra
uma conta de anúncios real (Brazilleads).

O que falta **não é código** — é a validação operacional que o próprio projeto exige antes
de se considerar o MVP "pronto" (doc 08, Semana 5): rodar auditorias completas em contas
reais de perfis diferentes e comparar com o julgamento de um analista humano. Isso não se
resolve escrevendo mais código, só usando o sistema de verdade ao longo do tempo.

Durante esta sessão, **8 bugs reais** foram encontrados (testando o sistema de verdade,
nunca só lendo o código) e corrigidos — listados na íntegra na seção 4. Isso é o valor real
de ter chegado a testar contra dado real: nenhum desses bugs teria aparecido só rodando a
suíte de testes com fixtures sintéticas.

---

## 2. O que está pronto (verificado nesta sessão, não por memória)

### 2.1 Infraestrutura

- **PostgreSQL 18** local (Laragon), banco `sentinela`, `pg_hba.conf` em modo `trust`
  (decisão documentada, doc 07 §7.4). **Atenção:** este cluster já foi reinicializado do
  zero uma vez durante o desenvolvimento (perda de banco/roles); runbook de recuperação
  documentado em `README.md` §2.2b.
- Roles `sentinela_mcp` (sujeito a RLS) e `sentinela_dashboard` (`BYPASSRLS`, só `SELECT`)
  — grants conferidos, batendo com doc 03 §3.3.
- Migrations `001_init.sql` e `002_ga4.sql` aplicadas (`schema_migrations`: versões 1 e 2).
- `.env` configurado com `DATABASE_URL_MCP`/`DATABASE_URL_DASHBOARD`/`DATABASE_URL_MIGRATE`,
  `META_SYSTEM_USER_TOKEN` (real, validado), `GOOGLE_APPLICATION_CREDENTIALS` (real,
  validado), `META_API_VERSION=v25.0` (confirmado respondendo).

### 2.2 Servidor MCP — 19 ferramentas registradas (conferido via introspecção, não contagem manual)

**Grupo A — leitura de estrutura:** `set_active_client`, `list_clients`,
`get_account_overview`, `get_campaigns`, `get_adsets`, `get_ads`, `get_creatives`,
`get_audiences`.
**Grupo B — insights:** `get_insights`, `snapshot_account`, `get_metrics_series`.
**Grupo C — registro (banco):** `save_diagnosis`, `save_recommendation`, `log_decision`,
`log_execution`, `save_learning`, `query_history`, `get_benchmarks`.
**GA4:** `get_ga4_report`.

Todas com envelope `{"ok":..., "data"/"error":...}` (`logging_mw.py::logged_tool`), log em
`tool_logs` antes/depois da execução, redação automática de campos com `token|secret|credential`
no nome.

### 2.3 Guard-rails (docs 07 §7.3)

- **G1** (`meta/client.py::MetaReadOnlyClient`): só GET; bloqueia override `?method=`,
  bloqueia `batch`. Testado (`test_guardrails.py`).
- **G2** (boot check): recusa iniciar se o token tiver `ads_management`. Testado com
  mock **e** validado ao vivo com o token real (só tem `ads_read`).
- **G3**: nenhuma ferramenta de escrita na Meta existe no código — verificável por leitura,
  não por configuração.
- **G4**: regra comportamental no `CLAUDE.md`.
- **G5**: `tool_logs` cobre toda chamada.

### 2.4 Checklist de auditoria — `checklists/auditoria_v1.yaml`

15 checks ativos (TRK-04 é candidato v1.1, deliberadamente fora), **todos com handler
mecânico implementado** — isso não estava assim no início da sessão; só BUD-01, BUD-02 e
CRE-01 tinham handler quando a sessão começou. Mapa completo em
`analysis/anomalies.py::CHECK_HANDLERS`, travado por teste
(`tests/unit/test_checklist_coverage.py`) contra o YAML nos dois sentidos (todo check_id
do YAML tem handler; nenhum handler referencia check_id inexistente).

| Seção | Checks | Handler |
|---|---|---|
| tracking | TRK-01 | `analysis/reconcile.py::reconcile_campaign` |
| tracking | TRK-02, TRK-03 | `analysis/anomalies.py` |
| estrutura | STR-01..04 | `analysis/anomalies.py` |
| orçamento | BUD-01..04 | `analysis/anomalies.py` |
| criativos | CRE-01..04 | `analysis/anomalies.py` |
| síntese | SYN-01, SYN-02 | nenhum (checks `processo`, não geram diagnóstico por desenho) |

### 2.5 Dashboard — 13 rotas, todas GET (confirmado via `app.openapi()`)

`/`, `/clients/{slug}`, `/clients/{slug}/snapshots`, `/clients/{slug}/metrics`,
`/clients/{slug}/audits/{audit_run_id}`, `/clients/{slug}/diagnoses`,
`/clients/{slug}/recommendations`, `/clients/{slug}/decisions`,
`/clients/{slug}/executions`, `/clients/{slug}/learnings`, `/benchmarks`, `/reports`, `/logs`.

Somente leitura em duas camadas (banco: role sem grant de escrita; código: nenhuma rota
não-GET, testado). Sparkline SVG gerado no servidor (`dashboard/sparkline.py`), sem lib
externa. **Não implementado** (opcional, doc 11 §11.3): partials HTMX (`hx-get` para trocar
fragmento sem reload) — hoje toda navegação é reload de página inteira via query params;
funciona, só não é o padrão de interatividade mais rico que o doc 11 cita como possível.

### 2.6 Prompts de orquestração — `prompts/`

- `auditoria.md` (12,8 KB) — roteiro-mestre, amarra as 14 etapas do doc 06 aos nomes reais
  das ferramentas e handlers.
- `relatorio_template.md` (4,9 KB) — as 7 seções do doc 06 §6.3.
- `copywriting.md` (3,6 KB) — Nível 4 texto (doc 01), rascunho de copy/estrutura, nunca
  escrita real.

### 2.7 Suíte de testes — 113 testes, 113 passando

| Arquivo | Testes | Cobre |
|---|---|---|
| `test_anomalies.py` | 6 | motor genérico de anomalia (`detect_anomaly`, gates) |
| `test_anomalies_structural.py` | 33 | os 11 handlers estruturais novos (STR/TRK/BUD/CRE) |
| `test_checklist_coverage.py` | 4 | drift YAML ↔ `CHECK_HANDLERS` |
| `test_context_scope.py` | 5 | `SCOPE_VIOLATION` |
| `test_dashboard_routes.py` | 3 | sem rota de escrita (código + banco) |
| `test_guardrails.py` | 10 | G1 + G2 |
| `test_logging_mw.py` | 5 | envelope `{"ok":...}`, redação de segredos |
| `test_normalize.py` | 10 | conversão de centavos, mapeamento de conversões, `check_primary_event_coverage` |
| `test_reconcile.py` | 10 | TRK-01, `click_session_ratio` |
| `test_registry_validation.py` | 15 | validação C1-C5 (evidence, hypothesis, ranges, `priority_score`) |
| `test_data_integrity.py` (integration) | 6 | trigger append-only de `decisions`, upsert idempotente |
| `test_isolation.py` (integration) | 6 | RLS por tabela, piso `n≥5` + dominância de `get_benchmarks_agg` |

### 2.8 Credenciais reais — configuradas e validadas nesta máquina

- **Meta:** App "Sentinela" (ID `1524553902780527`), Business "Brazilleads"
  (ID `1041666607459638`), System User "Sentinela Auditoria" (ID `61592482481836`),
  token só `ads_read`, expiração 60 dias. Validado: G2 passa, `me/adaccounts` responde,
  `snapshot_account` real funcionou.
- **GA4:** service account `ga4-reader@gen-lang-client-0584461144.iam.gserviceaccount.com`,
  chave em `secrets/ga4-service-account.json` (git-ignorado). Validado: autentica e obtém
  token do Google. **Não validado ainda:** nenhuma chamada `runReport` real, porque falta
  o Property ID de uma propriedade GA4 com a service account concedida como Leitor.
- **Google Ads:** nada configurado, nada implementado (ver seção 5.3).

### 2.9 Clientes cadastrados no banco

| slug | client_id | ad_account | Estado |
|---|---|---|---|
| `acme` | 49 | `act_1000000001` (fictício) | Demonstração — dados 100% sintéticos, gerados para popular o dashboard (snapshots, métricas com anomalia proposital, diagnóstico, recomendação, decisão, execução, aprendizado). `target_cpa=50`. |
| `brazilleads` | 50 | `act_1384106136900043` (real) | Cliente real. `snapshot_account` já rodou 2×: primeira vez com o bug de granularidade (corrigido e recoletado), segunda vez correta — 3 campanhas, 3 conjuntos, 8 anúncios, ~22-25 linhas de métrica por nível, 90 dias de janela. **`target_cpa` e `primary_event` ainda não confirmados com o operador** (ver seção 6.1). |

---

## 3. O que NÃO está pronto / não foi feito

- **Validação Semana 5 do MVP (doc 08):** zero auditorias completas comparadas com analista
  humano. É o gate formal de "MVP aprovado" — nada substitui isso, nem mais código.
- **`tests/unit/test_checklist_regression.py` (doc 09 §9.3):** não existe. Depende de
  fixtures congeladas das 3 contas de validação da Semana 5 — não faz sentido construir
  antes disso existir de verdade.
- **GA4 nunca testado contra propriedade real** (falta Property ID + acesso concedido).
- **Google Ads:** zero linhas de código. Arquitetura de extensão descrita no doc 16 §16.1,
  nada implementado — nem ferramenta MCP, nem coluna `platform`, nem `entity_type='ad_group'`.
- **Fases 2-5 (docs 12-15):** corretamente não iniciadas — todas dependem do gate do MVP.
- **HTMX partials do dashboard** (interatividade sem reload) — não implementado, doc 11
  cita como possível, não obrigatório.
- **Backup do Postgres:** nenhum. O cluster já se perdeu uma vez nesta sessão (ver seção 4,
  bug #3). Aceitável para o degrau "1 cliente" (doc 16 §16.3), mas é risco real, não hipotético
  — já aconteceu.

---

## 4. Bugs reais encontrados e corrigidos nesta sessão (ordem cronológica)

Nenhum destes apareceu só lendo o código — todos só ficaram visíveis rodando o sistema de
verdade (testes com banco real, ou chamadas reais à API da Meta). Registro aqui porque é
o tipo de conhecimento que se perde se não for escrito.

1. **`get_benchmarks_agg` — incompatibilidade de tipo.** `RETURNS TABLE(mediana numeric,...)`
   mas `percentile_cont()` devolve `double precision` → `DatatypeMismatch` ao tentar retornar
   um agregado válido (só aparecia com dado suficiente para passar do piso `n≥5`, por isso
   não tinha sido pego antes). Corrigido com cast explícito, na migration e no banco vivo.
2. **`click_session_ratio` invertido** em `analysis/reconcile.py` — calculava
   `clicks_meta / sessions_ga4`; o exemplo numérico do próprio doc 05 §5.3
   (`clicks=4300, sessions=3700 → ratio=0.86`) só bate com `sessions_ga4 / clicks_meta`.
   Corrigido.
3. **Cluster Postgres reinicializado do zero** (não é bug de código, mas incidente real de
   ambiente) — banco `sentinela` e roles sumiram; `pg_hba.conf` voltou para `md5`. Causa raiz
   desconhecida (suspeita: Laragon reextraiu os binários do Postgres). Reconstruído do zero;
   runbook documentado em `README.md` §2.2b para não perder tempo se acontecer de novo.
4. **Fixture de teste tentava `DELETE` em `decisions`** (`test_data_integrity.py`) — a própria
   trigger append-only que o teste valida bloqueava a limpeza da fixture. Corrigido com
   `ALTER TABLE ... DISABLE/ENABLE TRIGGER` só no teardown de teste.
5. **Granularidade de métricas colapsada** — `snapshot_account` só coletava insights em
   nível de campanha, e `FIELDS_INSIGHTS` não pedia `campaign_id` explicitamente. A Graph
   API não inclui o id "de graça" só por causa do parâmetro `level` — sem pedir
   explicitamente, `row.get("campaign_id", ad_account_id)` caía no fallback e todas as
   campanhas de uma conta colapsavam numa única linha por data, sobrescrevendo umas às
   outras silenciosamente. Confirmado ao vivo na conta Brazilleads (3 campanhas viraram 1
   entidade fantasma). Corrigido: `FIELDS_INSIGHTS` agora pede `campaign_id,adset_id,ad_id`;
   `snapshot_account` coleta os 3 níveis (como o doc 02 B2 sempre especificou, mas a
   implementação original só fazia nível campanha); nunca mais existe fallback para
   `ad_account_id` — se o id faltar, a linha é pulada com aviso, nunca persistida errada.
6. **`get_account_overview` falhava sempre.** `FIELDS_ACCOUNT` pedia o campo `business`,
   que exige `business_management` — permissão que o token não tem por escolha deliberada
   (doc 07 §7.2, "testar sem primeiro"). Campo removido (não era consumido em lugar nenhum
   do código).
7. **`primary_event` sem verificação** — achado ao vivo: `clients.primary_event="purchase"`
   (default do `seed.py`) mas a conta Brazilleads é de geração de leads (`[LEADS]` no nome
   das campanhas), e nenhum `action_type` parecido com `lead`/`purchase`/
   `complete_registration` apareceu em 90 dias de dados. Isso zeraria todo check de
   conversão/CPA em silêncio. Vez de tratar isso como "esse cliente específico está mal
   configurado", virou melhoria genérica: `snapshot_account` agora sempre avisa
   (`meta/normalize.py::check_primary_event_coverage`) se houve spend mas nenhuma linha
   bateu com o `primary_event` configurado — vale para qualquer cliente futuro mal
   cadastrado, não só este.
8. **Modo interativo do `scripts/seed.py` inacessível.** `--primary-event` tem
   `default="purchase"` (valor truthy), então `any(vars(args).values())` nunca era `False`
   mesmo sem nenhum argumento — o `elif` que deveria detectar "modo interativo" nunca
   disparava. Testado de verdade com stdin simulado (`printf ... | python seed.py`), achado
   quebrado, corrigido para usar `len(sys.argv) == 1`, retestado com sucesso.

---

## 5. O que deverá ser desenvolvido, melhorado ou otimizado

### 5.1 Prioridade alta — bloqueia ou distorce a validação real

- **Confirmar `primary_event` e `target_cpa` do cliente Brazilleads** com o operador antes
  de fechar qualquer diagnóstico de conversão/CPA para ele — a auditoria real desse cliente
  ficou pausada exatamente nesse ponto (ver seção 6.1).
- **GA4 Property ID + acesso concedido** para pelo menos um cliente, para validar
  `get_ga4_report`/`reconcile.py` contra dado real pela primeira vez — hoje só foi validada
  a autenticação, nunca uma consulta de verdade.
- **Rodar o protocolo da Semana 5 (doc 08)** assim que houver 2-3 contas reais de perfis
  diferentes — é o único caminho para o MVP sair de "código pronto" para "validado".

### 5.2 Prioridade média — robustez que vale a pena antes de escalar para mais clientes

- **`test_checklist_regression.py`** (doc 09 §9.3) — construir assim que houver fixtures
  reais da Semana 5; a estrutura (fixtures + `expected_flags_v1.json`) já está desenhada
  no doc, só falta o dado real para congelar.
- **Cobertura de teste do fluxo completo de `snapshot_account`** (hoje validado só ao vivo
  contra a API real, sem teste automatizado com mock que fixe o comportamento de
  "pular linha sem id, nunca usar fallback perigoso" — o bug #5 da seção 4 merece um teste
  de regressão dedicado, não só a correção).
- **Backup do Postgres** — mesmo no degrau "1 cliente", já perdemos o cluster uma vez nesta
  sessão. Um `pg_dump` agendado (mesmo que manual, semanal) evitaria repetir a reconstrução.
- **Rate limit agregado** quando houver mais de 1 cliente sendo coletado (doc 10, risco #3,
  doc 16 §16.3) — hoje só há 1 conta real, então não foi exercitado.

### 5.3 Prioridade baixa / horizonte — só quando houver demanda nomeada (doc 16, doc 18)

- **Google Ads** (doc 16 §16.1) — nenhuma linha de código. Se o operador decidir priorizar:
  coluna `platform` em `ad_accounts`, `entity_type` ganha `'ad_group'`, cliente HTTP próprio
  (`src/google_ads/client.py`), checklist com campo `platform:` por check. Credencial é um
  processo separado e mais lento que Meta (Developer Token com aprovação do Google + OAuth,
  não Service Account simples) — vale iniciar esse processo cedo se o operador já sabe que
  vai precisar, independentemente de quando o código for escrito (mesmo padrão do doc 13
  §13.3 para `ads_management`).
- **CRM** (doc 16 §16.2) — não implementado, sem cliente/CRM nomeado ainda.
- **Inteligência competitiva / Ad Library** (doc 18) — avaliado e documentado, não
  implementado, sem demanda nomeada.
- **Fases 2-5** (docs 12-15) — arquitetura pronta nos docs, zero código, corretamente
  aguardando o gate do MVP.
- **HTMX partials no dashboard** (doc 11 §11.3) — cosmético/UX, não bloqueia nada.

---

## 6. Pendências abertas que só o operador resolve

### 6.1 Cliente Brazilleads (auditoria real pausada aqui)

1. Qual é o evento de conversão real configurado no Pixel/CAPI? (`lead`,
   `complete_registration`, um customizado como `offsite_content_view_add_meta_leads`, ou
   é de fato um gap de tracking — pixel/CAPI não disparando o evento certo?)
2. Há um CPA-alvo para esse cliente?
3. A conta estar 100% pausada (todas as campanhas/conjuntos/anúncios) é esperado (pausa
   estratégica) ou é novidade?

### 6.2 GA4

Property ID de pelo menos uma propriedade GA4, com o e-mail
`ga4-reader@gen-lang-client-0584461144.iam.gserviceaccount.com` já concedido como Leitor
(Admin → Property Access Management) — sem isso não dá pra validar `get_ga4_report` contra
dado real.

### 6.3 Google Ads (se for seguir adiante)

Ver seção 5.3 — decisão de priorizar ou não, e se sim, iniciar o processo de Developer
Token (demorado, aprovação do Google) independente de quando o código for escrito.

### 6.4 Limpeza/decisão sobre o cliente `acme`

Dados 100% sintéticos, só para visualizar o dashboard antes de haver dado real. Remover
quando não fizer mais falta (ou manter como sandbox permanente de demonstração — decisão
do operador, não tem custo real mantê-lo).

---

## 7. Como usar este documento em sessões futuras

- Leia isto **depois** do `CLAUDE.md` e **antes** de qualquer trabalho novo — ele já reflete
  o estado real verificado, evita redescobrir o que já foi descoberto aqui.
- Se algo aqui divergir do código na hora de ler (é esperado — o projeto continua andando),
  **confie no código**, não neste documento — e, se fizer sentido, atualize este arquivo ou
  gere um novo com a data corrente, sem apagar o histórico de bugs da seção 4 (tem valor
  mesmo depois de corrigido: mostra o tipo de erro que esse sistema tende a cometer —
  fallback silencioso, campo de permissão elevada pedido sem necessidade, lógica de
  detecção de modo CLI com valor default enganoso).
