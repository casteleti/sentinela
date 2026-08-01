-- Migration 001 — schema inicial (PostgreSQL 18)
-- Espec.: docs/03-schema-banco.md §3.2 e §3.3
-- Pré-requisito: roles sentinela_mcp e sentinela_dashboard já criados (fora deste
-- fluxo, ver README.md) — GRANT abaixo falha com erro claro se não existirem.

CREATE TABLE IF NOT EXISTS schema_migrations (
  version INT PRIMARY KEY,
  applied_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE clients (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  slug VARCHAR(64) NOT NULL UNIQUE,
  name VARCHAR(255) NOT NULL,
  primary_event VARCHAR(64) NOT NULL DEFAULT 'purchase',
  target_cpa NUMERIC(12,2),
  target_roas NUMERIC(8,4),
  ga4_property_id VARCHAR(32),
  notes TEXT,
  created_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE ad_accounts (
  id VARCHAR(32) PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  name VARCHAR(255),
  currency CHAR(3),
  timezone_name VARCHAR(64),
  status SMALLINT,
  ga4_property_id VARCHAR(32),
  created_at TIMESTAMP NOT NULL DEFAULT now()
);
-- clients e ad_accounts: roster, SEM RLS (doc 03 §3.2).

CREATE TABLE entity_snapshots (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  ad_account_id VARCHAR(32) NOT NULL REFERENCES ad_accounts(id),
  snapshot_date DATE NOT NULL,
  entity_type TEXT NOT NULL CHECK (entity_type IN ('campaign','adset','ad','creative','audience')),
  entity_id VARCHAR(32) NOT NULL,
  parent_id VARCHAR(32),
  name VARCHAR(255),
  status VARCHAR(32),
  effective_status VARCHAR(32),
  objective VARCHAR(64),
  optimization_goal VARCHAR(64),
  bid_strategy VARCHAR(64),
  daily_budget NUMERIC(14,2),
  lifetime_budget NUMERIC(14,2),
  learning_stage VARCHAR(32),
  targeting_summary JSONB,
  extra JSONB,
  UNIQUE (entity_type, entity_id, snapshot_date)
);
CREATE INDEX ix_snap_acct_date ON entity_snapshots (ad_account_id, snapshot_date);
CREATE INDEX ix_snap_client ON entity_snapshots (client_id);
CREATE INDEX ix_snap_entity_lookup ON entity_snapshots (entity_type, entity_id, snapshot_date DESC);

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
  conversions NUMERIC(10,2),
  conversion_value NUMERIC(14,2),
  cpa NUMERIC(12,2), roas NUMERIC(8,4),
  actions_raw JSONB,
  collected_at TIMESTAMP NOT NULL DEFAULT now(),
  UNIQUE (entity_type, entity_id, date)
);
CREATE INDEX ix_metrics_lookup ON metrics_daily (entity_type, entity_id, date);
CREATE INDEX ix_metrics_acct_date ON metrics_daily (ad_account_id, date);
CREATE INDEX ix_metrics_client ON metrics_daily (client_id);

CREATE TABLE diagnoses (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  ad_account_id VARCHAR(32) NOT NULL REFERENCES ad_accounts(id),
  audit_run_id UUID NOT NULL,
  check_id VARCHAR(16) NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('info','atencao','critico')),
  finding TEXT NOT NULL,
  evidence JSONB NOT NULL,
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
  hypothesis TEXT NOT NULL,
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
  client_id BIGINT NOT NULL REFERENCES clients(id),
  PRIMARY KEY (recommendation_id, diagnosis_id)
);

CREATE TABLE decisions (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  recommendation_id BIGINT NOT NULL REFERENCES recommendations(id),
  client_id BIGINT NOT NULL REFERENCES clients(id),
  decision TEXT NOT NULL CHECK (decision IN ('aprovada','rejeitada','adiada')),
  decided_by VARCHAR(128) NOT NULL,
  reason TEXT NOT NULL,
  decided_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION decisions_append_only() RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'decisions e append-only: % nao permitido (mudanca de ideia = novo registro)', TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER decisions_no_update BEFORE UPDATE ON decisions
  FOR EACH ROW EXECUTE FUNCTION decisions_append_only();
CREATE TRIGGER decisions_no_delete BEFORE DELETE ON decisions
  FOR EACH ROW EXECUTE FUNCTION decisions_append_only();

CREATE TABLE executions (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  recommendation_id BIGINT NOT NULL UNIQUE REFERENCES recommendations(id),
  client_id BIGINT NOT NULL REFERENCES clients(id),
  executed_by VARCHAR(128) NOT NULL,
  executed_at TIMESTAMP NOT NULL,
  notes TEXT,
  remeasure_on DATE NOT NULL,
  result_summary TEXT,
  outcome TEXT CHECK (outcome IN (NULL,'hipotese_confirmada','hipotese_refutada','inconclusivo'))
);
CREATE INDEX ix_exec_remeasure ON executions (remeasure_on, outcome);

CREATE TABLE learnings (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  scope TEXT NOT NULL CHECK (scope IN ('cliente','geral')),
  client_id BIGINT REFERENCES clients(id),
  statement TEXT NOT NULL,
  epistemic_status TEXT NOT NULL
    CHECK (epistemic_status IN ('hipotese','testado_1x','validado','refutado','desatualizado')),
  evidence_refs JSONB,
  revalidate_after DATE NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT now(),
  updated_at TIMESTAMP NOT NULL DEFAULT now(),
  CHECK ((scope='cliente' AND client_id IS NOT NULL) OR (scope='geral' AND client_id IS NULL))
);

CREATE TABLE tool_logs (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  session_id VARCHAR(64) NOT NULL,
  client_id BIGINT REFERENCES clients(id),
  tool_name VARCHAR(64) NOT NULL,
  params_redacted JSONB NOT NULL,
  status TEXT CHECK (status IN ('ok','error','scope_violation')),
  duration_ms INT,
  items_returned INT,
  called_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX ix_toollogs_client_time ON tool_logs (client_id, called_at);
CREATE INDEX ix_toollogs_status ON tool_logs (status);

-- ── Roles e RLS (doc 03 §3.3) ────────────────────────────────────────────
-- Pré-requisito: CREATE ROLE sentinela_mcp / sentinela_dashboard já executado
-- (README.md, fora deste script, por rastreabilidade e por não versionar senha).

GRANT SELECT, INSERT, UPDATE ON
  entity_snapshots, metrics_daily, diagnoses, recommendations, recommendation_diagnoses,
  decisions, executions, learnings, tool_logs
  TO sentinela_mcp;
GRANT SELECT, INSERT, UPDATE ON clients, ad_accounts TO sentinela_mcp;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO sentinela_mcp;
REVOKE UPDATE, DELETE ON decisions FROM sentinela_mcp;

GRANT SELECT ON ALL TABLES IN SCHEMA public TO sentinela_dashboard;

ALTER TABLE entity_snapshots         ENABLE ROW LEVEL SECURITY;
ALTER TABLE metrics_daily            ENABLE ROW LEVEL SECURITY;
ALTER TABLE diagnoses                ENABLE ROW LEVEL SECURITY;
ALTER TABLE recommendations          ENABLE ROW LEVEL SECURITY;
ALTER TABLE recommendation_diagnoses ENABLE ROW LEVEL SECURITY;
ALTER TABLE decisions                ENABLE ROW LEVEL SECURITY;
ALTER TABLE executions               ENABLE ROW LEVEL SECURITY;
ALTER TABLE learnings                ENABLE ROW LEVEL SECURITY;
ALTER TABLE tool_logs                ENABLE ROW LEVEL SECURITY;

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
CREATE POLICY client_isolation ON learnings
  USING (client_id = current_setting('app.client_id', true)::bigint OR client_id IS NULL);
CREATE POLICY client_isolation_select ON tool_logs FOR SELECT
  USING (client_id = current_setting('app.client_id', true)::bigint OR client_id IS NULL);
CREATE POLICY log_always_insertable ON tool_logs FOR INSERT
  WITH CHECK (true);
-- Sem esta policy, log_tool_call_end (UPDATE de status/duration_ms apos a chamada)
-- e silenciosamente filtrado pela RLS (0 linhas afetadas, sem erro) — bug real
-- encontrado no smoke test desta implementacao. Atualizar o proprio log da sessao
-- e operacional, nao um dado de cliente que precise de isolamento por client_id.
CREATE POLICY log_always_updatable ON tool_logs FOR UPDATE
  USING (true) WITH CHECK (true);

-- ── get_benchmarks_agg (doc 02 C7 / doc 03 §3.3) ────────────────────────
-- SECURITY DEFINER: unico ponto que ve mais de um cliente por definicao.
-- Implementa o piso n>=5 (COUNT DISTINCT client_id) e a regra de dominancia
-- (nenhum cliente > 50% do spend do grupo). Nunca retorna client_id.
CREATE OR REPLACE FUNCTION get_benchmarks_agg(p_metric text, p_objective text, p_period text)
RETURNS TABLE(mediana numeric, p25 numeric, p75 numeric, n int)
SECURITY DEFINER
LANGUAGE plpgsql AS $$
DECLARE
  v_days int;
  v_n int;
  v_dominance numeric;
BEGIN
  IF p_metric NOT IN ('cpa','roas','ctr','cpc','cpm','frequency') THEN
    RAISE EXCEPTION 'metric % nao suportada', p_metric;
  END IF;

  v_days := CASE p_period
    WHEN 'last_7d' THEN 7
    WHEN 'last_30d' THEN 30
    WHEN 'last_90d' THEN 90
    ELSE NULL
  END;
  IF v_days IS NULL THEN
    RAISE EXCEPTION 'period invalido: % (use last_7d|last_30d|last_90d)', p_period;
  END IF;

  DROP TABLE IF EXISTS _bench_tmp;
  EXECUTE format(
    'CREATE TEMP TABLE _bench_tmp ON COMMIT DROP AS
       SELECT m.client_id, AVG(m.%I) AS valor, SUM(m.spend) AS spend_total
       FROM metrics_daily m
       JOIN (
         SELECT DISTINCT ON (entity_id) entity_id, objective
         FROM entity_snapshots
         WHERE entity_type = ''campaign''
         ORDER BY entity_id, snapshot_date DESC
       ) e ON e.entity_id = m.entity_id
       WHERE m.entity_type = ''campaign''
         AND e.objective = %L
         AND m.date >= CURRENT_DATE - %L::int
         AND m.%I IS NOT NULL
       GROUP BY m.client_id',
    p_metric, p_objective, v_days, p_metric
  );

  SELECT COUNT(DISTINCT client_id) INTO v_n FROM _bench_tmp;

  IF v_n < 5 THEN
    RAISE EXCEPTION 'INSUFFICIENT_N: apenas % cliente(s) distinto(s) no grupo (piso = 5)', v_n;
  END IF;

  SELECT MAX(spend_total) / NULLIF(SUM(spend_total), 0) INTO v_dominance FROM _bench_tmp;
  IF v_dominance IS NULL OR v_dominance > 0.5 THEN
    RAISE EXCEPTION 'INSUFFICIENT_N: regra de dominancia violada (participacao do maior cliente = %, limite 0.5)',
      round(COALESCE(v_dominance, 1), 3);
  END IF;

  RETURN QUERY
    SELECT
      (percentile_cont(0.5) WITHIN GROUP (ORDER BY valor))::numeric,
      (percentile_cont(0.25) WITHIN GROUP (ORDER BY valor))::numeric,
      (percentile_cont(0.75) WITHIN GROUP (ORDER BY valor))::numeric,
      v_n
    FROM _bench_tmp;
END;
$$;
REVOKE ALL ON FUNCTION get_benchmarks_agg FROM PUBLIC;
GRANT EXECUTE ON FUNCTION get_benchmarks_agg TO sentinela_mcp;
GRANT EXECUTE ON FUNCTION get_benchmarks_agg TO sentinela_dashboard;  -- doc 11 §11.3, rota /benchmarks

INSERT INTO schema_migrations (version) VALUES (1);
