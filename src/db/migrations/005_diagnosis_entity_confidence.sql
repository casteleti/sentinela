-- Migration 005 -- entidade em diagnoses + confianca explicita (Docs/16-extensibilidade.md
-- SS16.6 item 4 / GR-08, e GR-18 do SS16.12). Aditiva, ambas colunas nullable.

ALTER TABLE diagnoses
  ADD COLUMN entity_type TEXT CHECK (entity_type IN ('account','campaign','adset','ad')),
  ADD COLUMN entity_id VARCHAR(32),
  ADD COLUMN confidence TEXT CHECK (confidence IN ('alto','medio','baixo'));

ALTER TABLE recommendations
  ADD COLUMN confidence TEXT CHECK (confidence IN ('alto','medio','baixo'));

CREATE INDEX ix_diag_entity ON diagnoses (client_id, entity_type, entity_id) WHERE entity_id IS NOT NULL;

COMMENT ON COLUMN diagnoses.entity_type IS
  'Nullable -- muitos checks (ex. TRK-01, reconciliacao) sao a nivel de conta, sem entidade especifica. Preenchido quando o check e sobre campaign/adset/ad (doc 16 SS16.6 item 4).';
COMMENT ON COLUMN diagnoses.entity_id IS
  'Junto com entity_type, permite ao guardrail "uma variavel por vez" (GR-08) detectar quando duas recomendacoes abertas tocam a mesma entidade.';
COMMENT ON COLUMN diagnoses.confidence IS
  'Nullable -- GR-18 (doc 16 SS16.12): nivel de confianca explicito, alem da evidencia numerica ja obrigatoria (CLAUDE.md regra 3). Opcional para nao quebrar chamadas existentes.';
COMMENT ON COLUMN recommendations.confidence IS
  'Mesma semantica de diagnoses.confidence -- GR-18.';

INSERT INTO schema_migrations (version) VALUES (5);
