-- Migration 004 -- tags de taxonomia controlada em learnings (Docs/16-extensibilidade.md SS16.7)
-- Aditiva. NAO reaproveita evidence_refs (contrato documentado em doc 02/doc 03
-- como list[int] de recommendation_id -- misturar tags ali quebraria esse
-- contrato para leitores existentes). Coluna nova, nullable, sem CHECK rigido
-- (vocabulario validado em codigo por analysis/taxonomy.py, nao trava migration
-- se o vocabulario evoluir).

ALTER TABLE learnings ADD COLUMN tags JSONB;

COMMENT ON COLUMN learnings.tags IS
  'Vocabulario controlado (angulo/formato/funnel_stage), validado por analysis/taxonomy.py antes de gravar. NULL = sem tag ainda (nao obrigatorio).';

INSERT INTO schema_migrations (version) VALUES (4);
