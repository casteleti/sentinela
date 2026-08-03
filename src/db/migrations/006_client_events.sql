-- Migration 006 -- eventos externos anotados (Docs/16-extensibilidade.md SS16.11
-- item 2, GR-19). Antes disso, feriado/mudanca de politica/promocao de
-- concorrente so viviam como texto livre em clients.notes -- nao consultavel
-- de forma estruturada ao interpretar uma anomalia.

CREATE TABLE client_events (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  event_date DATE NOT NULL,
  tipo TEXT NOT NULL CHECK (tipo IN ('feriado','mudanca_politica','promocao_concorrente','outro')),
  descricao TEXT NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX ix_client_events_client_date ON client_events (client_id, event_date);

GRANT SELECT, INSERT, UPDATE ON client_events TO sentinela_mcp;
GRANT SELECT ON client_events TO sentinela_dashboard;

ALTER TABLE client_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY client_isolation ON client_events
  USING (client_id = current_setting('app.client_id', true)::bigint);

INSERT INTO schema_migrations (version) VALUES (6);
