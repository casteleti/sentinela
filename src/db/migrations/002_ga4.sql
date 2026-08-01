-- Migration 002 — modulo tracking GA4 (docs/03-schema-banco.md §3.2b, docs/05)

CREATE TABLE ga4_metrics_daily (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  property_id VARCHAR(32) NOT NULL,
  date DATE NOT NULL,
  campaign_name VARCHAR(255),
  source VARCHAR(128),
  medium VARCHAR(64),
  sessions INT,
  key_events NUMERIC(10,2),
  revenue NUMERIC(14,2),
  collected_at TIMESTAMP NOT NULL DEFAULT now(),
  UNIQUE NULLS NOT DISTINCT (property_id, date, campaign_name, source, medium)
);
CREATE INDEX ix_ga4_client_date ON ga4_metrics_daily (client_id, date);

GRANT SELECT, INSERT, UPDATE ON ga4_metrics_daily TO sentinela_mcp;
GRANT SELECT ON ga4_metrics_daily TO sentinela_dashboard;

ALTER TABLE ga4_metrics_daily ENABLE ROW LEVEL SECURITY;
CREATE POLICY client_isolation ON ga4_metrics_daily
  USING (client_id = current_setting('app.client_id', true)::bigint);

INSERT INTO schema_migrations (version) VALUES (2);
