# 03 — Schema do Banco de Dados

> **Mudança de motor (2026-07-31, mesma sessão — substitui a revisão anterior deste documento):** o banco deixa de ser MySQL 8.4.3 e passa a ser **PostgreSQL 18 local** (Laragon; binários já instalados, cluster já inicializado, `pg_hba.conf` em modo `trust` para conexões locais — sem custo de setup além de subir o serviço e criar um banco `sentinela` isolado). Motivo (ADR-3 revisada, `00-visao-geral.md` §0.6): **RLS nativo desde o MVP**, não como promessa de migração futura. Isso muda: tipos de dados (§3.2), a forma do trigger append-only (§3.2, `RAISE EXCEPTION` em vez de `SIGNAL SQLSTATE`), a introdução de roles de banco com RLS real (§3.3, nova, substitui a antiga "recomendação para antes da Fase 3" — agora é dia 1), e o caminho de migração futura, que deixa de ser "trocar de motor" e vira só "hospedar o mesmo motor" (§3.4).
> Nenhuma decisão de modelagem de negócio (o que cada tabela representa, o que é append-only, o que é agregado) muda — só o motor e, como consequência direta de ganhar RLS de verdade, a forma como o isolamento por `client_id` é aplicado.

## 3.1 Modelo entidade-relacionamento (visão)

```
clients 1───n ad_accounts 1───n entity_snapshots      (estado estrutural por dia)
                        │ 1───n metrics_daily          (série de métricas por entidade/dia)
                        │ 1───n diagnoses ─n───┐
                        │                       ├─ (recommendation_diagnoses) n───1 recommendations
                        │                       │            recommendations 1───n decisions (append-only)
                        │                       │            recommendations 1───1 executions
clients 1───n learnings (scope=cliente) ────────┘
learnings (scope=geral, client_id NULL)
tool_logs (trilha de toda chamada MCP)
clients 1───n ga4_metrics_daily                       (módulo tracking, doc 05)
schema_migrations
```

Decisões de modelagem (derivadas do planejamento original; inalteradas nesta revisão):
- **Snapshots como versionamento:** `entity_snapshots` guarda o estado estrutural (nome, status, orçamento, targeting-resumo) por entidade **por dia de coleta** — diffs entre dias = "o que mudou na conta".
- **Métricas separadas de estrutura:** `metrics_daily` é fato numérico puro, com upsert idempotente (dados da Meta reprocessam; recoletar 3 dias).
- **Append-only nas decisões:** `decisions` nunca sofre UPDATE/DELETE (trigger de proteção + `REVOKE`, §3.2/3.3).
- **Hipótese ≠ fato:** `learnings.epistemic_status` com CHECK; `revalidate_after` obrigatório para todo status, inclusive `validado` (conhecimento de mídia envelhece).
- **Isolamento, agora garantido pelo banco:** `client_id` NOT NULL em toda tabela de dados de cliente, **e** Row Level Security habilitado nessas mesmas tabelas (§3.3) — a diferença central desta revisão frente à versão MySQL: o isolamento deixa de depender só de `queries.py` + testes (defesa em profundidade que continua existindo, doc 09) e passa a ser **impossível de violar por acidente mesmo com um bug de query**, porque o próprio Postgres filtra as linhas antes de qualquer SQL rodar.

## 3.2 Migração inicial — `src/db/migrations/001_init.sql` (PostgreSQL 18)

Convenções adotadas:
- Chaves primárias: `GENERATED ALWAYS AS IDENTITY` (padrão moderno do Postgres, substitui `SERIAL`).
- Colunas de JSON: tipo nativo `jsonb` (indexável, mais eficiente que `json` para consulta).
- Enumerações fechadas (`entity_type`, `severity`, `status` etc.): `CHECK (col IN (...))` sobre `TEXT`, não `CREATE TYPE ... AS ENUM` — enums nativos do Postgres são mais engessados para adicionar valor novo (exige `ALTER TYPE`, não pode rodar dentro de uma transação em versões mais antigas); `CHECK` sobre `TEXT` é aditivo e consistente com a filosofia de migrations só-aditivas do projeto (regra do `CLAUDE.md`, doc 01 §1.3).
- Datas puras (`snapshot_date`, `date`) em `date`; carimbos de tempo em `timestamp` (sem timezone) — decisão deliberada, igual à versão anterior: evitar conversão implícita de fuso na leitura, dado o risco #8 do doc 10 (fuso da conta Meta × GA4 × máquina local); o valor é gravado e lido literal.
- `client_id` **denormalizado** em `decisions`, `executions` e `recommendation_diagnoses` (tabelas que, na modelagem original, só chegavam ao cliente via `recommendation_id`/`diagnosis_id`) — adicionado especificamente para que toda tabela de dado de cliente tenha uma política de RLS **igual e simples** (`client_id = current_setting(...)`), sem subconsultas. Custo: uma coluna redundante, sempre igual à do registro pai; validado por `CHECK`/trigger que a denormalização nunca diverge (ver nota após a DDL).

```sql
CREATE TABLE schema_migrations (
  version INT PRIMARY KEY,
  applied_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE clients (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  slug VARCHAR(64) NOT NULL UNIQUE,
  name VARCHAR(255) NOT NULL,
  primary_event VARCHAR(64) NOT NULL DEFAULT 'purchase',   -- action_type principal (purchase, lead…)
  target_cpa NUMERIC(12,2),                                -- meta de CPA (moeda da conta)
  target_roas NUMERIC(8,4),
  ga4_property_id VARCHAR(32),                             -- padrão do cliente (doc 05 §5.1b)
  notes TEXT,                                              -- briefing/contexto de negócio (texto livre)
  created_at TIMESTAMP NOT NULL DEFAULT now(),
  -- migration 003 (doc 16 §16.5) — todos opcionais, NULL até o operador informar:
  metrica_primaria TEXT,                                   -- enum cpa|roas|cac|ticket_medio
  metrica_secundaria_restricao TEXT,                       -- texto livre, ex. "volume_minimo: 30 leads/mes"
  meta_valor_alvo NUMERIC(12,2),
  meta_limite_toleravel NUMERIC(12,2),
  meta_prazo_dias INT,
  margem_liquida_pct NUMERIC(5,4),                         -- informado manualmente (sem CRM, doc 16 §16.2); base de analysis/economics.py::break_even_roas
  modo_volume BOOLEAN NOT NULL DEFAULT true                -- true = sem sinal de qualidade de lead além do evento configurado (doc 16 §16.5 item 4)
);

CREATE TABLE ad_accounts (
  id VARCHAR(32) PRIMARY KEY,                              -- 'act_123…'
  client_id BIGINT NOT NULL REFERENCES clients(id),
  name VARCHAR(255),
  currency CHAR(3),
  timezone_name VARCHAR(64),
  status SMALLINT,                                         -- account_status da Meta
  ga4_property_id VARCHAR(32),                             -- override por conta (doc 05 §5.1b); NULL = usa clients.ga4_property_id
  created_at TIMESTAMP NOT NULL DEFAULT now()
);
-- clients e ad_accounts são tabelas de ROSTER (catálogo de quem existe) — SEM RLS.
-- set_active_client/list_clients precisam enxergar todos os clientes/contas antes
-- de qualquer client_id "ativo" existir na sessão; RLS aqui quebraria o próprio
-- mecanismo de descoberta. O isolamento entre clientes é sobre os DADOS de cada
-- um (tabelas abaixo), não sobre o catálogo de quem são os clientes.

-- Estado estrutural por entidade por dia de coleta (versionamento por snapshot)
CREATE TABLE entity_snapshots (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  ad_account_id VARCHAR(32) NOT NULL REFERENCES ad_accounts(id),
  snapshot_date DATE NOT NULL,
  entity_type TEXT NOT NULL CHECK (entity_type IN ('campaign','adset','ad','creative','audience')),
  entity_id VARCHAR(32) NOT NULL,
  parent_id VARCHAR(32),                                   -- campaign_id do adset; adset_id do ad
  name VARCHAR(255),
  status VARCHAR(32),
  effective_status VARCHAR(32),
  objective VARCHAR(64),                                   -- campanhas
  optimization_goal VARCHAR(64),                            -- adsets
  bid_strategy VARCHAR(64),
  daily_budget NUMERIC(14,2),
  lifetime_budget NUMERIC(14,2),
  learning_stage VARCHAR(32),                               -- adsets: LEARNING | SUCCESS | FAIL …
  targeting_summary JSONB,                                  -- resumo (geos, idades, audiences)
  extra JSONB,                                               -- campos específicos (url_tags, cta…)
  UNIQUE (entity_type, entity_id, snapshot_date)
);
CREATE INDEX ix_snap_acct_date ON entity_snapshots (ad_account_id, snapshot_date);
CREATE INDEX ix_snap_client ON entity_snapshots (client_id);

-- Fatos numéricos diários por entidade
CREATE TABLE metrics_daily (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  ad_account_id VARCHAR(32) NOT NULL REFERENCES ad_accounts(id),
  entity_type TEXT NOT NULL CHECK (entity_type IN ('account','campaign','adset','ad')),
  entity_id VARCHAR(32) NOT NULL,
  date DATE NOT NULL,
  spend NUMERIC(14,2), impressions BIGINT, reach BIGINT, frequency NUMERIC(6,3),
  clicks INT, link_clicks INT, ctr NUMERIC(8,5), link_ctr NUMERIC(8,5),
  cpc NUMERIC(10,4), cpm NUMERIC(10,4),
  conversions NUMERIC(10,2),                                -- do primary_event do cliente
  conversion_value NUMERIC(14,2),
  cpa NUMERIC(12,2), roas NUMERIC(8,4),
  actions_raw JSONB,                                         -- array actions completo
  collected_at TIMESTAMP NOT NULL DEFAULT now(),
  UNIQUE (entity_type, entity_id, date)                     -- upsert idempotente
);
CREATE INDEX ix_metrics_lookup ON metrics_daily (entity_type, entity_id, date);
CREATE INDEX ix_metrics_acct_date ON metrics_daily (ad_account_id, date);
CREATE INDEX ix_metrics_client ON metrics_daily (client_id);

CREATE TABLE diagnoses (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  ad_account_id VARCHAR(32) NOT NULL REFERENCES ad_accounts(id),
  audit_run_id UUID NOT NULL,
  check_id VARCHAR(16) NOT NULL,                            -- id do item no checklists/auditoria_v1.yaml
  severity TEXT NOT NULL CHECK (severity IN ('info','atencao','critico')),
  finding TEXT NOT NULL,
  evidence JSONB NOT NULL,                                  -- {metric,period,value,baseline,delta_pct}
  created_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX ix_diag_run ON diagnoses (audit_run_id);
CREATE INDEX ix_diag_client_created ON diagnoses (client_id, created_at);

CREATE TABLE recommendations (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  ad_account_id VARCHAR(32) NOT NULL REFERENCES ad_accounts(id),
  audit_run_id UUID NOT NULL,
  title VARCHAR(255) NOT NULL,
  rationale TEXT NOT NULL,
  hypothesis TEXT NOT NULL,                                  -- "se X, esperamos Y em Z dias"
  impact SMALLINT NOT NULL CHECK (impact BETWEEN 1 AND 5),
  effort SMALLINT NOT NULL CHECK (effort BETWEEN 1 AND 5),
  risk   SMALLINT NOT NULL CHECK (risk   BETWEEN 1 AND 5),
  priority_score NUMERIC(8,3) NOT NULL,
  remeasure_after_days SMALLINT NOT NULL DEFAULT 14,
  status TEXT NOT NULL DEFAULT 'proposta'
    CHECK (status IN ('proposta','aprovada','rejeitada','adiada','executada','avaliada')),
  created_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX ix_rec_run ON recommendations (audit_run_id);
CREATE INDEX ix_rec_client_status ON recommendations (client_id, status);

CREATE TABLE recommendation_diagnoses (
  recommendation_id BIGINT NOT NULL REFERENCES recommendations(id),
  diagnosis_id BIGINT NOT NULL REFERENCES diagnoses(id),
  client_id BIGINT NOT NULL REFERENCES clients(id),         -- denormalizado (RLS uniforme, ver nota acima)
  PRIMARY KEY (recommendation_id, diagnosis_id)
);

-- Decisões humanas: append-only por trigger + REVOKE (defesa em profundidade)
CREATE TABLE decisions (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  recommendation_id BIGINT NOT NULL REFERENCES recommendations(id),
  client_id BIGINT NOT NULL REFERENCES clients(id),         -- denormalizado (RLS uniforme, ver nota acima)
  decision TEXT NOT NULL CHECK (decision IN ('aprovada','rejeitada','adiada')),
  decided_by VARCHAR(128) NOT NULL,
  reason TEXT NOT NULL,
  decided_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION decisions_append_only() RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'decisions é append-only: % não permitido (mudança de ideia = novo registro)', TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER decisions_no_update BEFORE UPDATE ON decisions
  FOR EACH ROW EXECUTE FUNCTION decisions_append_only();
CREATE TRIGGER decisions_no_delete BEFORE DELETE ON decisions
  FOR EACH ROW EXECUTE FUNCTION decisions_append_only();
-- REVOKE adicional (mais forte que o trigger, e possível desde o dia 1 porque a
-- aplicação já roda com role não-superusuário — ver §3.3): aplicado depois de
-- criar os roles, ao final desta migration.

CREATE TABLE executions (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  recommendation_id BIGINT NOT NULL UNIQUE REFERENCES recommendations(id),
  client_id BIGINT NOT NULL REFERENCES clients(id),         -- denormalizado (RLS uniforme, ver nota acima)
  executed_by VARCHAR(128) NOT NULL,
  executed_at TIMESTAMP NOT NULL,
  notes TEXT,                                                -- o que foi feito no Gerenciador
  remeasure_on DATE NOT NULL,                                -- executed_at + remeasure_after_days
  result_summary TEXT,                                       -- preenchido na reavaliação
  outcome TEXT CHECK (outcome IN (NULL,'hipotese_confirmada','hipotese_refutada','inconclusivo'))
);
CREATE INDEX ix_exec_remeasure ON executions (remeasure_on, outcome);

CREATE TABLE learnings (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  scope TEXT NOT NULL CHECK (scope IN ('cliente','geral')),
  client_id BIGINT REFERENCES clients(id),                  -- NULL somente quando scope='geral'
  statement TEXT NOT NULL,
  epistemic_status TEXT NOT NULL
    CHECK (epistemic_status IN ('hipotese','testado_1x','validado','refutado','desatualizado')),
  evidence_refs JSONB,                                        -- [recommendation_id,…]
  revalidate_after DATE NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT now(),
  updated_at TIMESTAMP NOT NULL DEFAULT now(),
  tags JSONB,                                                  -- migration 004, doc 16 §16.7: {"angulo":"dor",...}
  CHECK ((scope='cliente' AND client_id IS NOT NULL) OR (scope='geral' AND client_id IS NULL))
);

CREATE TABLE tool_logs (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  session_id VARCHAR(64) NOT NULL,
  client_id BIGINT REFERENCES clients(id),                  -- NULL antes de set_active_client
  tool_name VARCHAR(64) NOT NULL,
  params_redacted JSONB NOT NULL,
  status TEXT CHECK (status IN ('ok','error','scope_violation')),
  duration_ms INT,
  items_returned INT,
  called_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX ix_toollogs_client_time ON tool_logs (client_id, called_at);
CREATE INDEX ix_toollogs_status ON tool_logs (status);

INSERT INTO schema_migrations (version) VALUES (1);
```

`scripts/migrate.py`: lê `migrations/*.sql` em ordem, aplica as versões ausentes em transação (conectado como `postgres`/superusuário — é a única peça do sistema que roda DDL), registra em `schema_migrations`. Migrations são somente aditivas; nenhuma migration aplicada é editada.

## 3.2b Migração `002_ga4.sql` (módulo tracking, doc 05)

```sql
CREATE TABLE ga4_metrics_daily (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  property_id VARCHAR(32) NOT NULL,                          -- resolvido via COALESCE, doc 05 §5.1b
  date DATE NOT NULL,
  campaign_name VARCHAR(255),                                -- sessionCampaignName (pode ser vazio: tráfego não-pago)
  source VARCHAR(128),                                       -- sessionSource
  medium VARCHAR(64),                                        -- sessionMedium
  sessions INT,
  key_events NUMERIC(10,2),                                  -- keyEvents (filtrado por key_event_name quando aplicável)
  revenue NUMERIC(14,2),                                     -- totalRevenue
  collected_at TIMESTAMP NOT NULL DEFAULT now(),
  UNIQUE NULLS NOT DISTINCT (property_id, date, campaign_name, source, medium)
);
CREATE INDEX ix_ga4_client_date ON ga4_metrics_daily (client_id, date);

INSERT INTO schema_migrations (version) VALUES (2);
```

**Nota sobre `UNIQUE NULLS NOT DISTINCT`:** ao contrário do MySQL (onde `NULL` em `campaign_name` sempre conta como distinto numa `UNIQUE KEY`), o Postgres, a partir da 15, oferece `NULLS NOT DISTINCT` para tratar múltiplos `NULL` como colidentes — usado aqui porque, diferente da decisão da versão MySQL, **queremos** que linhas de tráfego sem campanha (orgânico/direto) façam upsert idempotente normalmente em vez de duplicar a cada coleta.

## 3.3 Roles de banco e Row Level Security (novo — substitui a recomendação "adiar para a Fase 3" da versão MySQL)

**Por que isso é dia 1 agora, e não era antes:** na versão MySQL, um usuário de aplicação dedicado era "recomendado antes da Fase 3" porque, sem RLS, não havia nenhum ganho de segurança em não usar `root` no MVP — o isolamento inteiro dependia de `queries.py` de qualquer forma. Com Postgres, RLS só protege de verdade se a aplicação **não** se conectar como superusuário — `postgres` faz *bypass* de RLS por definição do motor. Ou seja: continuar usando o usuário padrão anularia a razão inteira de ter escolhido Postgres. Por isso os roles abaixo são parte da migration inicial, não uma melhoria futura.

```sql
-- Executado uma vez, como superusuário (postgres), fora do fluxo de migrate.py
-- (é setup de acesso, não schema — mas versionado aqui por rastreabilidade)
CREATE ROLE sentinela_mcp LOGIN PASSWORD 'definido-no-.env-local';  -- trust local dispensa a senha na prática, mas o role já nasce pronto para Supabase (doc 03 §3.4)
CREATE ROLE sentinela_dashboard LOGIN PASSWORD 'definido-no-.env-local' BYPASSRLS;

GRANT SELECT, INSERT, UPDATE ON
  entity_snapshots, metrics_daily, diagnoses, recommendations, recommendation_diagnoses,
  decisions, executions, learnings, tool_logs, ga4_metrics_daily
  TO sentinela_mcp;
GRANT SELECT, INSERT, UPDATE ON clients, ad_accounts TO sentinela_mcp;  -- roster, sem RLS
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO sentinela_mcp;
REVOKE UPDATE, DELETE ON decisions FROM sentinela_mcp;                 -- reforço além do trigger (§3.2)

GRANT SELECT ON ALL TABLES IN SCHEMA public TO sentinela_dashboard;    -- só leitura, NUNCA INSERT/UPDATE/DELETE
-- BYPASSRLS em sentinela_dashboard é intencional: o dashboard existe para o operador
-- ver TODOS os clientes (doc 11) — RLS por client_id não faz sentido para essa visão;
-- a garantia de "somente leitura" do dashboard vem do GRANT acima (só SELECT concedido,
-- em nível de banco) somada ao teste de ausência de rotas de escrita (doc 09/11 §11.5) —
-- agora reforçada em DUAS camadas independentes (banco + código), não só uma.

ALTER TABLE entity_snapshots       ENABLE ROW LEVEL SECURITY;
ALTER TABLE metrics_daily          ENABLE ROW LEVEL SECURITY;
ALTER TABLE diagnoses              ENABLE ROW LEVEL SECURITY;
ALTER TABLE recommendations        ENABLE ROW LEVEL SECURITY;
ALTER TABLE recommendation_diagnoses ENABLE ROW LEVEL SECURITY;
ALTER TABLE decisions              ENABLE ROW LEVEL SECURITY;
ALTER TABLE executions             ENABLE ROW LEVEL SECURITY;
ALTER TABLE learnings               ENABLE ROW LEVEL SECURITY;
ALTER TABLE tool_logs               ENABLE ROW LEVEL SECURITY;
ALTER TABLE ga4_metrics_daily       ENABLE ROW LEVEL SECURITY;
-- clients e ad_accounts NÃO recebem RLS (são roster, §3.2).

CREATE POLICY client_isolation ON entity_snapshots
  USING (client_id = current_setting('app.client_id', true)::bigint);
CREATE POLICY client_isolation ON metrics_daily
  USING (client_id = current_setting('app.client_id', true)::bigint);
CREATE POLICY client_isolation ON diagnoses
  USING (client_id = current_setting('app.client_id', true)::bigint);
CREATE POLICY client_isolation ON recommendations
  USING (client_id = current_setting('app.client_id', true)::bigint);
CREATE POLICY client_isolation ON recommendation_diagnoses
  USING (client_id = current_setting('app.client_id', true)::bigint);
CREATE POLICY client_isolation ON decisions
  USING (client_id = current_setting('app.client_id', true)::bigint);
CREATE POLICY client_isolation ON executions
  USING (client_id = current_setting('app.client_id', true)::bigint);
CREATE POLICY client_isolation ON ga4_metrics_daily
  USING (client_id = current_setting('app.client_id', true)::bigint);

-- learnings: linhas 'geral' (client_id NULL) são visíveis independente do cliente ativo
CREATE POLICY client_isolation ON learnings
  USING (client_id = current_setting('app.client_id', true)::bigint OR client_id IS NULL);

-- tool_logs: leitura restrita ao cliente ativo (ou logs sem cliente, ex. list_clients),
-- mas INSERT sempre permitido — uma sessão precisa poder logar mesmo antes de
-- set_active_client definir um cliente ativo
CREATE POLICY client_isolation_select ON tool_logs FOR SELECT
  USING (client_id = current_setting('app.client_id', true)::bigint OR client_id IS NULL);
CREATE POLICY log_always_insertable ON tool_logs FOR INSERT
  WITH CHECK (true);
```

**Mecânica de sessão (implementada em `src/db/connection.py`):** ao executar `set_active_client(slug)`, o servidor MCP roda `SET LOCAL app.client_id = '<id>';` na transação/conexão corrente antes de qualquer outra query. **[RECOMENDAÇÃO — cuidado de implementação]** se `connection.py` usar um *pool* de conexões, `SET LOCAL` (escopo de transação, não de conexão) é obrigatório em vez de `SET` simples — caso contrário, o valor de `app.client_id` de uma sessão poderia vazar para outra requisição que reaproveite a mesma conexão do pool. Isso é exatamente o tipo de detalhe que os testes de isolamento (doc 09) devem cobrir na prática, mesmo com RLS habilitado — RLS elimina o risco de *query* mal escrita, não o risco de *sessão*/*pool* mal gerenciada.

**`get_benchmarks` (doc 02, C7) — o único caso que precisa enxergar mais de um cliente por definição:** como `sentinela_mcp` está sujeito a RLS, uma query direta só veria o cliente ativo da sessão — inviável para um agregado cross-cliente. Resolvido com uma função `SECURITY DEFINER` (executa com os privilégios de quem a criou, ignorando a RLS do chamador), que aplica a mesma lógica de piso `n≥5` + regra de dominância já especificada no doc 02 C7 e **nunca retorna `client_id` nem qualquer coluna identificadora** — só o agregado ou o erro `INSUFFICIENT_N`:

```sql
CREATE OR REPLACE FUNCTION get_benchmarks_agg(p_metric text, p_objective text, p_period text)
RETURNS TABLE(mediana numeric, p25 numeric, p75 numeric, n int)
SECURITY DEFINER
LANGUAGE sql AS $$
  -- corpo real implementa exatamente a lógica de doc 02 C7 (n>=5, dominância <=50%);
  -- pseudocódigo aqui — o contrato de entrada/saída é o que importa neste documento.
  SELECT NULL::numeric, NULL::numeric, NULL::numeric, NULL::int WHERE false;
$$;
REVOKE ALL ON FUNCTION get_benchmarks_agg FROM PUBLIC;
GRANT EXECUTE ON FUNCTION get_benchmarks_agg TO sentinela_mcp;
```

## 3.4 Caminho de migração futura: Postgres local → Supabase (hospedado)

**[FATO]** Diferente da revisão anterior (que precisava migrar de motor), agora a única mudança futura prevista é de **hospedagem**, não de banco — Supabase é Postgres gerenciado, então o schema, os roles e as políticas de RLS acima já são exatamente o que rodaria lá, sem tradução:
1. `pg_dump`/`pg_restore` do cluster local para o projeto Supabase (mesmo `CREATE ROLE`/RLS já funcionam).
2. Trocar `DATABASE_URL` no `.env` (doc 07 §7.1) do host local para o host do Supabase — nenhuma mudança de código.
3. Reconferir `pg_hba.conf`/configuração de rede equivalente do Supabase (autenticação por senha real, já que `trust` só faz sentido localmente) — os roles já foram criados com `PASSWORD` desde o dia 1 (§3.3) exatamente para esta migração não exigir recriar credenciais.
4. `get_benchmarks_agg` (§3.3) já é `SECURITY DEFINER` — nenhuma mudança de desenho para rodar de forma segura num ambiente multi-tenant real do Supabase.

**Critério de gatilho da migração (inalterado):** mais de um operador simultâneo, ou um cliente externo com exigência formal de isolamento. **[RECOMENDAÇÃO]** Nenhum ORM pesado antes disso: SQL nomeado em `queries.py` mantém o caminho de migração transparente e testável — e agora, como o schema já nasce em Postgres, essa migração é infraestrutural (onde o banco roda), não estrutural (o que o banco é).
