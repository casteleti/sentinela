# 19 — Estado Atual do Projeto e Próximos Passos

> **v3 — atualizado em 2026-08-02**, cobrindo o trabalho feito depois da v2 (que já
> incorporava uma revisão crítica externa). Desde a v2: os 3 testes de regressão que
> faltavam foram escritos, backup/restore do Postgres foi implementado e testado de
> verdade, isolamento do dashboard ganhou prova executável, o dashboard foi
> redesenhado (tema escuro, stat tiles, hierarquia visual), o repositório Git foi
> criado e parcialmente publicado — **e um bloqueio novo e sério apareceu**: a API da
> Meta passou a recusar o token com `(#200) API access blocked`, confirmado ainda
> ativo nesta revisão (retestado, não é falha transitória).
>
> Mantém a mesma disciplina da v2: separa estado comprovado de interpretação, todo
> número foi conferido rodando o código real nesta sessão (não é recordação de
> conversa), identificadores reais ficam fora deste arquivo (`Docs/local/ambiente-real.md`,
> gitignorado). Se este documento divergir do código, **o código vence** — ver seção 9.

---

## 1. Resumo executivo

> **A implementação técnica do MVP está concluída, incluindo os itens de robustez
> identificados na v2 (backup, testes de regressão, isolamento do dashboard,
> redesign visual). A suíte automatizada (135/135) está íntegra. O MVP segue sem
> validação operacional** (Semana 5, doc 08) — e agora tem um **bloqueio ativo do
> lado da Meta** que impede qualquer leitura real até ser resolvido no Business
> Manager/App Dashboard (fora do meu alcance, seção 6).

| Dimensão | Estado | Evidência |
|---|---|---|
| Implementação técnica (docs 01-11) | Concluída | 19 ferramentas MCP, 15 checks mecânicos + 2 processuais, dashboard com 13 rotas redesenhado |
| Robustez identificada na v2 (backup, testes de regressão, isolamento) | Concluída | seção 2, itens antes em P0/P1/P2 agora fechados |
| Testes automatizados | 135/135 passando | seção 2.7 desagrega por arquivo |
| Integração Meta — autenticação | Validada **até 2026-08-01**; **bloqueada agora** | token tinha `ads_read` confirmado; API recusa tudo desde então (`#200 API access blocked`) |
| Integração Meta — leitura de dados | Validada parcialmente (antes do bloqueio) | 1 conta real (Brazilleads), coleta corrigida e correta |
| Integração GA4 — autenticação | Validada | service account autentica, obtém token do Google |
| Integração GA4 — leitura de dados | Não validada | falta Property ID (pendência do operador) |
| Backup do banco | Implementado e restauração testada de verdade | `scripts/backup_db.py`, seção 2.1 |
| Validação operacional (Semana 5, doc 08) | Não iniciada | depende do bloqueio da Meta ser resolvido primeiro |
| Prontidão para uso com cliente real | Bloqueada agora pelo item Meta | nada tecnicamente pendente além disso |
| Git/versionamento | Repositório criado, **parcialmente publicado** | 6 commits locais, só 1 no GitHub (seção 2.1) |

---

## 2. O que está pronto (verificado nesta sessão)

### 2.1 Infraestrutura

- **PostgreSQL 18** local, `pg_hba.conf` em `trust`, bind confirmado só em
  `127.0.0.1`/`::1` (sem mudança desde a v2).
- **Backup implementado e restauração comprovada** (novo desde a v2):
  `scripts/backup_db.py` — `pg_dump -Fc`, retenção automática dos 14 mais recentes,
  modo `--restore`. Testado de verdade: dump restaurado num banco temporário
  separado, dados conferidos linha a linha, banco de teste removido. **Falta só
  agendar** (Task Scheduler ou rotina manual) — decisão do operador, não código.
- **Git**: repositório inicializado, remote `https://github.com/casteleti/sentinela.git`.
  **6 commits locais, mas só o primeiro (`e097442`) está no GitHub** — os outros 5
  (testes de regressão, backup, isolamento do dashboard, redesign) estão só locais.
  Decisão de quando publicar é do operador.

### 2.2 Servidor MCP — 19 ferramentas (sem mudança desde a v2)

Grupos A/B/C + GA4, guard-rails G1-G5. Matriz de maturidade por ferramenta
(registrada/testada/exercitada ao vivo) inalterada desde a v2 — `get_audiences` e
`get_ga4_report` continuam nunca exercitadas ao vivo.

### 2.3 Checklist de auditoria (sem mudança desde a v2)

17 checks ativos, 15 com handler mecânico + 2 processuais (SYN-01 comportamental,
SYN-02 garantido por código e testado). Mapa em `analysis/anomalies.py::CHECK_HANDLERS`.

### 2.4 Dashboard — redesenhado (novo desde a v2)

13 rotas, mesma cobertura funcional da v2, mas **reformulado visualmente por
completo**:
- Tema escuro com paleta validada (skill `dataviz` — dark chart chrome + status
  palette testada contra contraste/daltonismo, valores usados sem alteração da
  referência).
- Stat tiles com dado agregado real: 6 na home (`queries.py::get_home_summary`,
  novo), 4 específicos por cliente na página de detalhe (diagnósticos abertos,
  recomendações pendentes, reavaliações pendentes, última coleta).
- Badges (ícone + cor + texto, nunca só cor) para severidade/status/decisão/outcome
  em toda tabela — macro reutilizável em `_macros.html`.
- Página do cliente reformulada: layout em grid de 2 colunas (diagnósticos/
  recomendações prioritários numa coluna larga; contas/snapshots/auditorias numa
  coluna estreita), decisões/execuções/aprendizados num grid compacto de 3 colunas,
  estados vazios como linha única em vez de tabela vazia inteira.
- Sparkline com marca refinada (linha 2px, marcador 8px com anel, área a 10% de
  opacidade — spec do skill `dataviz`).

Isolamento entre clientes (garantia de código, não de RLS — dashboard usa
`BYPASSRLS` por desenho, doc 03 §3.3) tem **prova executável** desde esta sessão:
`test_dashboard_isolation.py`, 7 testes, incluindo o cenário exato que uma revisão
crítica anterior levantou como hipotético (slug de um cliente + `audit_run_id` de
outro).

**Nota operacional para sessões futuras:** o processo do dashboard (`uvicorn`) só
recarrega templates `.html` sozinho — mudança em arquivo `.py` (routers, queries)
exige reiniciar o processo. Isso gerou um erro real (`kpi undefined`) durante esta
sessão até eu perceber que era o processo antigo, não um bug de código.

### 2.5 Prompts (sem mudança desde a v2)

### 2.6 Suíte de testes — 135 testes, 135 passando

Eram 120 na v2 (que já tinha fechado os 3 testes de regressão pendentes da v1).
+15 nesta rodada: `test_backup_db.py` (4), `test_dashboard_isolation.py` (7),
redação de segredos ampliada em `test_logging_mw.py` (+4).

| Arquivo | Testes |
|---|---|
| `test_anomalies.py` | 6 |
| `test_anomalies_structural.py` | 33 |
| `test_backup_db.py` | 4 |
| `test_checklist_coverage.py` | 4 |
| `test_context_scope.py` | 5 |
| `test_dashboard_routes.py` | 3 |
| `test_endpoints.py` | 2 |
| `test_guardrails.py` | 10 |
| `test_logging_mw.py` | 9 |
| `test_normalize.py` | 10 |
| `test_reconcile.py` | 10 |
| `test_registry_validation.py` | 15 |
| `test_seed_cli_mode.py` | 3 |
| `test_dashboard_isolation.py` (integration) | 7 |
| `test_data_integrity.py` (integration) | 6 |
| `test_isolation.py` (integration) | 6 |
| `test_snapshot_account_granularity.py` (integration) | 2 |
| **Total** | **135** |

Ressalva da v2 sobre cobertura rasa em alguns pontos (`get_ga4_report` sem nenhuma
execução, ciclo diagnóstico→execução sem teste ponta a ponta) **continua válida** —
nada nesta rodada tocou essas lacunas especificamente.

### 2.7 Clientes cadastrados

| slug | target_cpa | ga4_property_id |
|---|---|---|
| `acme` (demonstração sintética) | 50.00 | — |
| `brazilleads` (real) | **não confirmado** | **não configurado** |

Sem mudança desde a v2 — ambas as pendências (seção 6.1/6.2) continuam abertas.

---

## 3. Bugs reais — sem mudança desde a v2

Os 8 bugs da v2 continuam todos corrigidos, e os 3 que faltavam teste de regressão
(#5, #6, #8) já o têm desde a rodada anterior. Nenhum bug novo de código apareceu
nesta sessão — só o incidente operacional já descrito na seção 2.4 (processo do
dashboard precisa reiniciar para pegar mudança de `.py`), que não é um bug, é uma
característica do `uvicorn` sem `--reload`.

---

## 4. 🔴 Bloqueio ativo — API da Meta ("API access blocked")

**Confirmado ainda ativo nesta revisão** (retestado agora, não é falha transitória
de rede): toda chamada à Graph API retorna `(#200) API access blocked` para o token
configurado. O mesmo token funcionou mais cedo em 2026-08-01 (`snapshot_account`
real, descoberta de conta via `/me/adaccounts`).

**Isto não tem solução por código.** Precisa ser investigado no Business
Manager/App Dashboard da Meta (IDs em `Docs/local/ambiente-real.md`):
- Alertas de segurança ou de política na conta/app.
- Status de revisão do app (`Sentinela`).
- Status do System User (`Sentinela Auditoria`) — permissões ainda atribuídas?
- E-mails recentes da Meta sobre restrição de acesso.

**Efeito prático:** bloqueia qualquer nova coleta real, a validação da Semana 5, e a
confirmação de `primary_event`/`target_cpa` da Brazilleads por inspeção de dado real
(ainda dá para perguntar essas duas coisas diretamente ao operador, sem depender da
API).

---

## 5. O que falta — atualizado

### 5.0 Antes P0, agora concluído

~~Backup do PostgreSQL~~ ✓ · ~~Testes de regressão bugs #5/#6/#8~~ ✓ ·
~~Testes de isolamento do dashboard~~ ✓ · ~~Smoke test de contrato por endpoint~~ ✓ ·
~~Redação de segredos ampliada~~ ✓ · ~~Rastreamento de expiração de token (código)~~ ✓

### 5.1 P0 — o que resta de fato crítico

1. **Resolver o bloqueio da API da Meta** (seção 4) — sem isso, nada do lado Meta
   avança, incluindo qualquer novo diagnóstico real.
2. **Confirmar `primary_event`/`target_cpa` da Brazilleads** — não depende da API
   bloqueada, é pergunta direta ao operador (seção 6.1).

### 5.2 P1 — antes de considerar o MVP tecnicamente endurecido

3. **Validar `get_ga4_report` contra uma propriedade GA4 real** — depende do
   Property ID (seção 6.2), não de código novo.
4. **`test_checklist_regression.py`** (doc 09 §9.3) — ainda depende de fixtures
   reais da Semana 5, que por sua vez depende do item 1 acima.

### 5.3 P2 — sem urgência

- Agendar `scripts/backup_db.py` (Task Scheduler ou rotina manual) — script já
  funciona, só falta a automação de fato rodar sozinha.
- Entidade formal `audit_runs`, versionamento de commit/prompt/modelo por
  auditoria — deliberadamente adiado, mesma razão da v2 (especulativo sem volume
  real de auditorias ainda).

### 5.4 Horizonte — sem mudança (doc 16/18)

Google Ads, CRM, Ad Library — nada implementado, sem demanda nomeada.

---

## 6. Pendências que só o operador resolve

### 6.1 Cliente Brazilleads

1. Evento de conversão real (Pixel/CAPI) e CPA-alvo — ainda em aberto.
2. Conta 100% pausada — esperado ou novidade? (pergunta ainda não respondida)

### 6.2 GA4

Property ID + confirmar acesso da service account (e-mail em
`Docs/local/ambiente-real.md`).

### 6.3 🔴 Bloqueio da API Meta (seção 4)

Investigar no Business Manager/App Dashboard — é o item mais urgente agora, porque
bloqueia tudo que depende de dado real da Meta.

### 6.4 Git — publicar os 5 commits pendentes?

`git push` está pronto pra rodar assim que autorizado — nada tecnicamente pendente,
só a decisão de quando.

### 6.5 Agendar o backup

`scripts/backup_db.py` funciona sob demanda; falta decidir frequência/mecanismo de
agendamento automático.

### 6.6 Cliente `acme` (sem mudança)

Remover ou manter é indiferente tecnicamente.

---

## 7. Como usar este documento — hierarquia de confiança (sem mudança desde a v2)

1. Comportamento observado rodando o sistema de verdade.
2. Código atual.
3. Migrations e schema.
4. `CLAUDE.md`.
5. Docs 00-18.
6. Este documento.

Divergência crítica entre níveis é motivo de parar e reconciliar com o operador,
não de escolher o nível mais alto automaticamente.
