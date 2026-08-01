# 00 — Visão Geral e Roadmap Consolidado

> Documento-índice novo (revisão de planejamento completo, 2026-07-31). Ponto de entrada do pacote `Docs/`. Os documentos 01-10 especificam o MVP (Níveis 1-3); os documentos 11-18 estendem o planejamento até a versão madura. Convenção herdada: **[FATO]**, **[INFERÊNCIA]**, **[HIPÓTESE — validar na prática]**, **[RECOMENDAÇÃO]** — usada em todo conteúdo novo, sem exceção (ADR-5, §0.6).
> **Troca de motor de banco (2026-07-31, mesma sessão):** ADR-3 revisada — o banco deixa de ser MySQL 8.4.3 e passa a ser **PostgreSQL 18 local**, com RLS habilitado desde o MVP. Detalhes e justificativa em §0.6 (ADR-3 revisada). Docs 01, 03, 07, 09, 10, 11, 12, 13, 14, 15, 16 e 02 foram atualizados nesta mesma passada para refletir Postgres — nenhuma referência a MySQL deve restar como stack atual fora de notas históricas explícitas.
> **Consolidação (auditoria de prontidão, 2026-07-31):** este documento passa a funcionar como índice mestre de fato — mapa atualizado com o novo `18-inteligencia-competitiva.md` (§0.5), seção nova §0.6b registrando as decisões sobre os 5 achados de pesquisa externa avaliados nesta auditoria, e seção final §0.8 "Checklist de prontidão para desenvolvimento".

## 0.1 O que é o Sentinela

O Sentinela é um **agente especialista em mídia paga**, operado via Claude Code + servidor(es) MCP próprios + banco local, que evolui em **6 níveis de atuação** — de "ler e diagnosticar" até "executar mudanças de baixo risco sem esperar aprovação item a item, dentro de regras comprovadas". Hoje (MVP) ele opera nos Níveis 1-3, estritamente somente leitura na Meta. O planejamento deste pacote cobre até onde ele pode chegar, fase a fase, sem que nenhuma fase futura exija reescrever o que a fase anterior já construiu.

## 0.2 Os 6 níveis de atuação

| Nível | Nome | O que significa | Onde é especificado | Quando (fase) |
|---|---|---|---|---|
| 1 | Leitura | Coleta e interpretação de dados (Meta, GA4) | docs 01, 02, 03, 05 | MVP |
| 2 | Diagnóstico | Problemas, oportunidades, anomalias, com evidência obrigatória | doc 04 | MVP |
| 3 | Recomendação | Sugestões justificadas e priorizadas, decisão humana via chat | doc 02 (C2), doc 06 | MVP |
| 6 | Monitoramento contínuo | Acompanhamento agendado, alertas, aprendizado pós-execução — **antecipado**, porque ainda é só leitura | doc 12 | Fase 2 |
| 4 | Alteração assistida | Preparação de mudanças para aprovação (criar sempre em `PAUSED`) | doc 13 | Fase 3 |
| 5 | Execução controlada | Aplicar mudanças autorizadas (pausar/ativar/orçamento), aprovação por item, tetos, idempotência, rollback | doc 14 | Fase 4 |
| 5 (maturidade) | Automação de baixo risco | Mesmo Nível 5, para regras backtestadas, sem aprovação item a item | doc 15 | Fase 5 |

**Por que o Nível 6 vem antes dos Níveis 4-5 no roadmap:** a ordem dos números descreve uma escala de autonomia crescente, não a ordem de implementação. Monitoramento contínuo (Nível 6) não exige nenhuma permissão de escrita na Meta — é leitura mais frequente e mais automática. Antecipá-lo para "Fase 2" entrega valor real (detectar problema no dia em que acontece) sem esperar pelos pré-requisitos de plataforma (App Review, `ads_management`) que só as Fases 3+ exigem. Os Níveis 4-5, que de fato escrevem na Meta, ficam depois, justamente por dependerem desses pré-requisitos e por carregarem risco financeiro real.

## 0.3 Roadmap consolidado — fases, dependências, critérios de avanço, estimativas

| Fase | Nível(is) | Depende de | Critério de avanço (gate) | Estimativa de esforço [HIPÓTESE] |
|---|---|---|---|---|
| **MVP** (docs 01-10) | 1-3 | Credenciais Meta (`ads_read`) + GA4 (service account), doc 07 §7.2 | Gate da Semana 5-6 (doc 08): ≥80% correto-relevante, sessão <15min, zero `WriteAttemptBlocked` | 6 semanas (doc 08, já detalhado semana a semana) |
| **Dashboard** (doc 11) | — (transversal, não é um nível novo) | Schema do MVP existir e ter dado real para mostrar | Sem gate formal — é aditivo, não bloqueia nem é bloqueado por nenhuma fase | 1-2 semanas, pode rodar em paralelo com o fim do MVP ou logo depois |
| **Fase 2 — Monitoramento** (doc 12) | 6 (antecipado) | MVP aprovado no gate | Precisão de alerta (doc 12 §12.7): ≥80% correto-relevante, zero falso-positivo crítico não revisado, sustentado por 2 semanas | 3-4 semanas de implementação + mínimo 4 semanas de operação para atingir o gate de precisão |
| **Fase 3 — Alteração assistida** (doc 13) | 4 | Fase 2 com gate de precisão cumprido + pré-requisitos de plataforma (doc 13 §13.3: `ads_management`, possível App Review/Business Verification) | Doc 13 §13.7: 4-6 semanas de uso real sem estrutura ativada por engano; 100% das execuções com `approval_id` aprovado | 2-3 semanas de implementação + **tempo de plataforma incerto** (App Review/Business Verification, dias a semanas, fora do controle da equipe) + 4-6 semanas de operação |
| **Fase 4 — Execução controlada** (doc 14) | 5 | Critério de avanço da Fase 3 cumprido | Doc 14 §14.8: 4 semanas sem incidente (definição precisa no documento), ≥10 execuções no período, auditoria de `execution_changes` sem lacunas | 2-3 semanas de implementação + 4 semanas de operação (gate) |
| **Fase 5 — Automação de baixo risco** (doc 15) | 5 (maturidade) | Critério de avanço da Fase 4 cumprido | Doc 15 §15.2: por regra, ≥10 aprovações manuais históricas com ≥90% de hipótese confirmada, sign-off humano documentado | 1-2 semanas de implementação; tempo até uma regra específica acumular histórico suficiente **varia com o volume de uso**, não é só tempo de calendário |
| **Horizonte futuro** (doc 16): Google Ads, CRM, escala 1→10→100 | — (extensibilidade) | Demanda real e nomeada (não especulação) | Não há gate — é planejamento de arquitetura, não trabalho agendado | Não estimado — depende de qual extensão for priorizada e por quê |

**Leitura do "Agora" vs. "Horizonte futuro" (conforme o norte estratégico):** MVP + Fases 2-5 (Meta Ads completo + tracking) são o escopo que **será implementado**, em ordem, cada fase condicionada ao gate da anterior. O conteúdo do doc 16 (Google Ads, CRM, escala) é **planejamento de extensibilidade** — arquitetura pensada para não fechar portas, sem trabalho de implementação agendado até que exista uma necessidade concreta e nomeada.

## 0.4 Backlog priorizado

**Obrigatório MVP (docs 01-10, doc 08 semanas 1-6):**
- Servidor MCP de leitura completo (Grupos A/B/C, doc 02), guard-rails G1-G5 (doc 07).
- Banco PostgreSQL 18 local com schema completo e RLS habilitado (doc 03), incluindo `ga4_property_id` e `ga4_metrics_daily` desde o início (não é retrofit).
- Checklist v1 (doc 04) e reconciliação Meta×GA4 (doc 05).
- Ciclo de decisão via chat completo (doc 06), incluindo relatório `.md`.
- Suíte de testes (doc 09) incluindo, desde já, os testes de isolamento por `client_id` (defesa em profundidade complementar à RLS nativa do Postgres, não substituto dela) e o smoke test de guard-rails.
- As 3 auditorias de validação (doc 08, Semana 5) e calibração (Semana 6).

**Próxima fase (curto prazo, não depende de aprovação de plataforma):**
- Dashboard read-only (doc 11) — pode entrar em paralelo com o fechamento do MVP.
- Fase 2 — Monitoramento contínuo (doc 12).

**Futuro (depende de pré-requisitos de plataforma e de gates sequenciais):**
- Fase 3 — Alteração assistida (doc 13).
- Fase 4 — Execução controlada (doc 14).
- Fase 5 — Automação de baixo risco (doc 15).

**Horizonte (planejar extensibilidade agora; não implementar até haver demanda nomeada):**
- Google Ads como segundo módulo de plataforma (doc 16 §16.1).
- Integração de CRM para métrica de venda real (doc 16 §16.2).
- Migração de banco e infraestrutura para escala de 10→100 clientes (doc 16 §16.3).
- Inteligência competitiva via Ad Library (doc 18) — avaliada e classificada, sem gate de fase de escrita, mas sem demanda nomeada até o momento (doc 18 §18.6).

**Fora de escopo (proibições ativas, não apenas baixa prioridade, enquanto as condições abaixo não mudarem):**
- Qualquer ferramenta de escrita real na Meta antes da Fase 3 — sem exceção, sem "só desta vez" (regra 1 do `CLAUDE.md`, doc 01 §1.3).
- Qualquer coleta ou persistência de dado individual de audiência (PII) — vale para o MVP e para a futura integração de CRM (doc 16 §16.2, item 4).
- Uma segunda interface de gestão de decisões fora do chat (ADR-1, §0.6) — o dashboard nunca ganha um botão de aprovar/rejeitar enquanto esta ADR não for reaberta formalmente.
- Qualquer SGBD além do PostgreSQL 18 local já definido (ADR-3) — não avaliar SQLite/MySQL de novo, não avaliar outro motor; a única reavaliação prevista é de hospedagem (local → Supabase), não de motor (doc 03 §3.4).
- RLS/multiusuário antes do gatilho definido (>1 operador ou exigência formal de isolamento de cliente externo) — implementar isso antes seria trabalho especulativo sem necessidade comprovada.

## 0.5 Como este pacote de documentos se conecta

```
00-visao-geral.md ────────────── índice, roadmap, ADRs (este documento)
│
├─ MVP (somente leitura, Níveis 1-3)
│   01-arquitetura.md ─── diagrama geral, pastas, CLAUDE.md, dashboard incluído
│   02-mcp-tools-spec.md ─ ferramentas MCP de leitura + registro
│   03-schema-banco.md ─── schema PostgreSQL completo, com RLS
│   04-checklist-auditoria.md ─ regras de negócio versionadas
│   05-integracao-ga4.md ─ tracking, reconciliação
│   06-ciclo-decisao.md ── as 14 etapas, relatório
│   07-seguranca.md ────── credenciais, guard-rails G1-G5, seed.py
│   08-roadmap.md ──────── cronograma semana a semana do MVP
│   09-testes.md ───────── estratégia de testes, incl. isolamento client_id
│   10-riscos-tecnicos.md ─ riscos de engenharia
│
├─ Curto prazo (aditivo, não gated por plataforma)
│   11-dashboard.md ────── consulta somente leitura
│
└─ Fases futuras (escrita real na Meta, gated sequencialmente)
    12-fase2-monitoramento.md ──── Nível 6 antecipado
    13-fase3-alteracao-assistida.md ─ Nível 4
    14-fase4-execucao-controlada.md ─ Nível 5
    15-fase5-automacao.md ────────── Nível 5, maturidade
    16-extensibilidade.md ────────── Google Ads, CRM, escala (planejamento, não implementação)
    17-matriz-riscos-consolidada.md ─ riscos financeiros/jurídicos/plataforma/modelo
    18-inteligencia-competitiva.md ── Ad Library, avaliação de capacidade nova (planejamento, não implementação)
```

## 0.6 Registro formal de decisões arquiteturais (ADRs)

### ADR-1 — Gestão de decisões exclusivamente via chat

- **Contexto:** o MVP já registra aprovação/rejeição/execução via conversa com o agente (`log_decision`/`log_execution`, doc 06 §6.1, etapas 10-11). Ao planejar um frontend, havia a opção de um "app de gestão completo" com botões de aprovar/rejeitar.
- **Alternativas consideradas:** (a) app de gestão completo, substituindo ou reduzindo o papel do chat na decisão; (b) manter só o chat como interface de decisão, com um dashboard puramente informativo; (c) híbrido (dashboard com algumas ações de conveniência).
- **Escolha:** (b).
- **Justificativa:** o chat já produz `decided_by` e `reason` textual naturalmente, como parte da conversa — replicar isso em uma UI de formulário não adiciona capacidade, só duplica onde a lógica de decisão vive e onde ela pode divergir. Menor superfície, menor manutenção, e mantém a razão de decisão sempre em linguagem natural revisável (não um enum sem contexto).
- **Consequências:** o dashboard (doc 11) nunca tem rota de escrita; toda tela dele é derivada, nunca fonte. Qualquer recomendação futura de "adicionar um botão de aprovar" no dashboard é, por definição, uma proposta de reabrir esta ADR, não uma extensão incremental.
- **Condição de reavaliação:** mais de um operador precisando agir sobre o mesmo cliente sem estar na mesma sessão de chat; ou um cliente externo pedindo acesso de gestão próprio (não apenas leitura).

### ADR-2 — Dashboard em FastAPI + HTMX/Jinja2 (Python), não React nem PHP/Laravel

- **Contexto:** o ambiente local (Laragon) oferece PHP+MySQL nativamente e Node para React; o servidor MCP já é Python.
- **Alternativas consideradas:** (a) React+Vite consumindo uma API JSON; (b) backend PHP/Laravel separado, lendo o MySQL de forma independente do MCP; (c) FastAPI+HTMX no mesmo ecossistema Python do MCP, reaproveitando `src/db/queries.py`.
- **Escolha:** (c).
- **Justificativa:** reaproveitar `queries.py` significa que a garantia de isolamento por `client_id` (doc 09, testes obrigatórios) vale automaticamente para o dashboard, sem duplicar a lógica de acesso a dados em uma segunda linguagem com sua própria superfície de bugs. HTMX vendorizado remove a necessidade de build step (Node fica fora do caminho crítico, mesmo disponível no ambiente).
- **Consequências:** interatividade mais limitada que uma SPA React nativa (aceito — o dashboard é somente leitura e de baixo tráfego, um único operador). Gráficos ficam simples (SVG server-side) no MVP do dashboard.
- **Condição de reavaliação:** necessidade real de interatividade rica (dashboards com gráficos complexos, drag-and-drop) que HTMX não cubra bem; ou o dashboard precisar atender múltiplos usuários simultâneos com estado de UI mais sofisticado.

### ADR-3 — Banco PostgreSQL 18 local (Laragon), com RLS nativo desde o MVP

> **Revisão desta ADR (2026-07-31, mesma sessão):** a escolha original desta ADR foi MySQL 8.4.3 local, registrada e usada para escrever as versões anteriores dos docs 01/03/07/09/10/11/12-16. O operador reconsiderou ao saber que o mesmo ambiente Laragon **também** tem PostgreSQL 18.3 instalado (verificado: binários presentes, cluster já inicializado, `pg_hba.conf` em modo `trust` para conexões locais — sem custo de setup adicional além de subir o serviço e criar um banco `sentinela` isolado). Com os dois motores igualmente disponíveis sem custo, o critério de decisão deixou de ser "o que já está pronto" e passou a ser puramente técnico — e nesse critério, Postgres venceu. Esta ADR substitui a anterior; os docs 01/03/07/09/10/11/12-16 foram atualizados nesta mesma revisão para refletir Postgres.

- **Contexto:** os documentos originais (pré-Laragon) especificavam SQLite para o MVP com caminho de migração a Postgres. Depois, com o ambiente real do usuário, a escolha temporária foi MySQL 8.4.3 (já rodando). Descobriu-se em seguida que o mesmo ambiente também tem PostgreSQL 18.3 instalado (não rodando como serviço no momento, mas com cluster inicializado — já contém um banco de outro projeto não relacionado, que não é tocado; o Sentinela ganha seu próprio banco isolado no mesmo cluster).
- **Alternativas consideradas:** (a) manter SQLite, conforme planejamento original; (b) MySQL 8.4.3 local, decisão anterior desta mesma revisão; (c) PostgreSQL 18 local, com RLS habilitado desde a migration inicial, não como promessa de migração futura.
- **Escolha:** (c).
- **Justificativa:** com os dois motores já instalados e sem custo de setup diferencial, Postgres resolve de raiz o problema que a escolha por MySQL introduzia — RLS nativo faz o isolamento por `client_id` ser garantido **pelo banco**, não só por `queries.py` + testes (o que a ADR-3 anterior listava como consequência aceita, não como algo desejável). Também ganha `jsonb` (mais eficiente que o `JSON` do MySQL) e elimina inteiramente a necessidade de um caminho de migração de motor no futuro — o degrau de escala do doc 16 §16.3 deixa de exigir trocar de banco, só de hospedar o mesmo Postgres (Supabase é Postgres gerenciado).
- **Consequências:** RLS só protege de verdade se a aplicação **não** se conectar como superusuário — `postgres` (o usuário padrão do cluster) faz *bypass* de RLS por definição do Postgres. Por isso esta ADR exige, desde o dia 1 (não adiado para a Fase 3 como o "usuário dedicado" era no plano MySQL), pelo menos dois roles de aplicação sem privilégio de superusuário: `sentinela_mcp` (sujeito a RLS por `client_id`, usado pelo servidor MCP) e `sentinela_dashboard` (sem RLS, mas também sem nenhum privilégio de escrita concedido — o dashboard vê todos os clientes por design, já que é o operador humano olhando, mas nunca escreve). Detalhe completo em `03-schema-banco.md` §3.3.
- **Condição de reavaliação:** nenhuma prevista para trocar de motor de novo — Postgres já nasce com a propriedade que a ADR anterior projetava como necessidade futura. A única reavaliação prevista é de **hospedagem** (local → Supabase/Postgres gerenciado), pelo mesmo gatilho já usado antes: mais de um operador simultâneo, ou exigência formal de isolamento por parte de um cliente externo (doc 03 §3.4).

### ADR-4 — Guard-rails de escrita do MVP (G1-G5) permanecem intactos

- **Contexto:** decisão herdada do planejamento original, reafirmada explicitamente nesta revisão como "não reabrir".
- **Alternativas consideradas:** nenhuma — não é uma decisão em disputa; está aqui para registro formal, não para deliberação.
- **Escolha:** manter G1-G5 (doc 07 §7.3) exatamente como especificados; toda capacidade de escrita das Fases 3-5 nasce em um **segundo** servidor MCP (doc 13 §13.2), nunca modificando o servidor de leitura do MVP.
- **Justificativa:** é a base de segurança de todo o projeto; misturar escrita no mesmo processo do servidor de leitura destruiria a propriedade hoje testável de "este processo não sabe escrever na Meta".
- **Consequências:** nenhuma ferramenta de escrita existe até a Fase 3, sem exceção — inclusive para o próprio operador pedindo "só desta vez".
- **Condição de reavaliação:** nenhuma prevista. Isto não se reavalia; só se estende (docs 13-15), preservando o servidor original intocado.

### ADR-5 — Convenção epistêmica obrigatória em todo conteúdo novo

- **Contexto:** o padrão `[FATO]/[INFERÊNCIA]/[HIPÓTESE — validar na prática]/[RECOMENDAÇÃO]` já existia nos docs 01-10; esta revisão precisava decidir se mantinha o padrão nos documentos de fases futuras, cheios de números ainda não medidos (tetos, prazos, percentuais).
- **Alternativas consideradas:** (a) abandonar a convenção nos documentos novos, escrevendo com tom mais afirmativo; (b) manter a convenção em todo conteúdo novo, sem exceção.
- **Escolha:** (b).
- **Justificativa:** documentos de fases futuras (13-16) são exatamente onde a tentação de escrever números como se fossem medidos é maior — e exatamente onde isso seria mais perigoso (tetos financeiros, critérios de aprovação automática). Marcar `[HIPÓTESE]` de forma consistente é o que permite, mais tarde, saber o que já foi validado e o que ainda não foi.
- **Consequências:** praticamente todo threshold numérico nos docs 12-17 está marcado `[HIPÓTESE]` — isso é esperado e correto, não uma fraqueza do planejamento.
- **Condição de reavaliação:** nenhuma — é uma convenção de documentação permanente, não uma escolha técnica reversível.

## 0.6b Decisões sobre achados de pesquisa externa (auditoria de prontidão, 2026-07-31)

Duas pesquisas profundas sobre o estado da arte em agentes de mídia paga com Claude trouxeram 5 achados, cada um avaliado com critério técnico e registrado como mini-ADR no documento mais apropriado — nenhum foi incorporado automaticamente, e nenhum reabriu as decisões estratégicas já fechadas (ADR-1 a ADR-4 acima).

| # | Achado | Decisão | Onde está o registro completo |
|---|---|---|---|
| 1 | MCP oficial da Meta (`mcp.facebook.com/ads`, 29 ferramentas, leitura+escrita, rollout parcial) | **Não adotar agora** — rollout parcial desqualifica para o MVP; escrita sem confirmação/rollback conflita com o desenho das Fases 3-5; reavaliar concretamente na Fase 3 se envolvê-lo atrás do nosso `approval_id` fizer sentido | `07-seguranca.md` §7.6 |
| 2 | Claude Code headless (`cron`/VPS/GitHub Actions) como runtime operacional | **Adotar parcialmente** — headless local (Windows Task Scheduler), rejeitando a parte "hospedado" por contrariar a premissa "nada roda hospedado no MVP" (doc 01 §1.4) antes do gatilho de escala (doc 16 §16.3) | `12-fase2-monitoramento.md` §12.0 |
| 3 | BigQuery/warehouse-first como camada de verdade | **Não adotar como store primário** — padrão de escrita transacional do Sentinela não combina com o modelo do BigQuery; citado como possível espelho analítico futuro, não substituição do Postgres já escolhido (ADR-3) | `16-extensibilidade.md` §16.4 |
| 4 | Inteligência competitiva via Ad Library (varredura de concorrentes, fadiga de criativo) | **Avaliada e classificada, não implementada** — capacidade real (Nível 1/3 fraco), mas sem demanda nomeada hoje; documentada para não se perder | `18-inteligencia-competitiva.md` (novo) |
| 5 | Aprofundamento do checklist (de ~20 para dezenas de checks, prática de mercado) | **Reconhecida como trabalho contínuo pós-MVP** — formato YAML e teste de regressão já comportam o crescimento sem redesenho; não é uma mudança estrutural a fazer agora | `08-roadmap.md` (seção final) + `09-testes.md` §9.3 |

**Padrão comum às 5 decisões:** nenhuma foi um "sim" ou "não" reflexo — cada uma tem contexto, alternativas, justificativa e condição de reavaliação registrados no documento de destino, no mesmo formato das ADRs de §0.6. "Não adotar agora" é, nas 3 primeiras, uma resposta tão válida quanto "adotar" — e foi tratada como tal.

## 0.7 O que este documento não faz

Não decide **quando** cada fase começa em termos de calendário real (isso depende de disponibilidade do operador e de fatores fora do controle do projeto, como tempo de aprovação da Meta). As lacunas que dependiam de decisão humana foram, nesta auditoria de prontidão, resolvidas onde uma decisão técnica definitiva era possível (§0.8 lista o que restou).

## 0.8 Checklist de prontidão para desenvolvimento

Avaliação honesta, item a item, do que está **100% especificado e pronto para virar código** vs. o que **ainda depende de ação humana** antes de a Semana 1 (doc 08) começar.

### Pronto para codar sem nenhuma decisão pendente

- Schema completo em PostgreSQL 18, com RLS habilitado e `ga4_property_id`/override e `ga4_metrics_daily` desde a migration inicial (doc 03).
- Contrato de todas as ferramentas MCP de leitura e registro, incluindo `get_benchmarks` com piso `n≥5` + regra de dominância nomeados (doc 02).
- Versão da Graph API fixada em `v25.0`, com procedimento de reverificação para o dia 1 (doc 02 §2.0).
- Checklist v1 completo, com `TRK-04` formalmente adiado para v1.1 e changelog embutido (doc 04).
- Guard-rails G1-G5 e as 5 camadas de defesa contra escrita (doc 07 §7.3), inalterados.
- Contrato completo de `scripts/seed.py` no mesmo rigor das ferramentas MCP (doc 07 §7.2b).
- Estrutura de pastas, `CLAUDE.md` e convenções de código, incluindo a regra de teste de isolamento por PR (doc 01).
- Estratégia de testes completa, incluindo a suíte obrigatória de isolamento por `client_id` (doc 09).
- Especificação do dashboard read-only — rotas, stack, garantias técnicas (doc 11).
- Runtime da Fase 2 definido (Claude Code headless local) e schema de `alerts`/`source` (doc 12).

### Depende de ação humana antes de codar (não é lacuna de documentação — é ação real, fora do teclado)

1. **Credenciais Meta:** criar app Business, System User, gerar token `ads_read` (doc 07 §7.2) — pré-requisito literal da Semana 1.
2. **Credenciais GA4:** projeto GCP, service account, acesso Viewer por propriedade (doc 07 §7.2).
2b. **Subir o serviço PostgreSQL do Laragon** (hoje parado — verificado nesta sessão) e criar o banco `sentinela` isolado no cluster já existente (que tem dados de outro projeto, não tocados); criar os roles `sentinela_mcp`/`sentinela_dashboard` (doc 03 §3.3) antes de rodar `scripts/migrate.py`.
3. **Reconfirmar `META_API_VERSION=v25.0`** no changelog oficial no dia 1 real do desenvolvimento — pode já ter mudado entre esta revisão e o início do código (doc 02 §2.0).
4. **Cadastro real de clientes/contas** via `scripts/seed.py` (doc 07 §7.2b) — nenhum dado fictício resolve isso.
5. **Decisão de canal de alerta da Fase 2** (dashboard basta, ou precisa de notificação remota — e-mail real/Telegram/Pushover) — doc 12 §12.5, puramente uma preferência do operador.
6. **Início antecipado dos processos de plataforma da Fase 3** (`ads_management`, possível App Review/Business Verification) — prazo fora do controle da equipe, vale começar a investigar cedo mesmo antes de codar a Fase 3 (doc 13 §13.3).
7. **Todo valor marcado `[HIPÓTESE]`** neste pacote (piso de agregação, tetos financeiros da Fase 4, critérios numéricos de elegibilidade da Fase 5, janela de rollback, thresholds do checklist) — são pontos de partida deliberadamente estimados, não medições; validação é trabalho das semanas de operação real de cada fase, não algo a resolver no papel agora.
8. **Confirmação de que nenhum cliente atual/previsto tem múltiplas propriedades GA4 por conta** — o modelo de override em `ad_accounts` (doc 05 §5.1b) já cobre esse caso se ele existir, mas vale confirmar que o caso comum (1 propriedade por cliente) é de fato o caso real antes de assumir que o cadastro padrão basta.
9. **`pacote-tecnico-meta-ads-agent.zip`** e o documento-fonte `planejamento-agente-meta-ads.md`: o zip está desatualizado (só tem os docs 01-10 antigos) e o documento-fonte nunca esteve presente neste repositório — nenhum dos dois bloqueia o início do código, mas ambos são decisões de arquivo, não de arquitetura, que só o operador resolve (regenerar o zip, ou localizar/anexar o documento-fonte se existir).

Nenhum item da segunda lista é uma lacuna de especificação — são ações que só um humano, com acesso a contas reais e ao calendário real, pode executar. A documentação, por si, está pronta para a Semana 1 assim que os itens 1, 2 e 4 acima estiverem resolvidos.
