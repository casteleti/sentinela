-- Migration 007 -- desenho de extensao Google Ads (Docs/16-extensibilidade.md
-- SS16.1), primeira implementacao real: coluna `platform` em `ad_accounts`
-- (aditiva, default 'meta' para nao quebrar contas Meta ja cadastradas) e
-- `entity_type` ganha o valor novo 'ad_group', ao lado de 'adset' -- nao
-- reaproveita 'adset' para os dois (doc 16 SS16.1 item 2: learning_stage/
-- targeting_summary nao tem equivalente direto em ad groups do Google Ads).

ALTER TABLE ad_accounts ADD COLUMN platform TEXT NOT NULL DEFAULT 'meta'
  CHECK (platform IN ('meta','google_ads'));

ALTER TABLE entity_snapshots DROP CONSTRAINT entity_snapshots_entity_type_check;
ALTER TABLE entity_snapshots ADD CONSTRAINT entity_snapshots_entity_type_check
  CHECK (entity_type IN ('campaign','adset','ad','creative','audience','ad_group'));

ALTER TABLE metrics_daily DROP CONSTRAINT metrics_daily_entity_type_check;
ALTER TABLE metrics_daily ADD CONSTRAINT metrics_daily_entity_type_check
  CHECK (entity_type IN ('account','campaign','adset','ad','ad_group'));

INSERT INTO schema_migrations (version) VALUES (7);
