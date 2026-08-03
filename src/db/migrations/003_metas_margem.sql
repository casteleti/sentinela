-- Migration 003 -- metas, restricoes e margem por cliente (Docs/16-extensibilidade.md SS16.5)
-- Aditiva. clients e roster SEM RLS (001_init.sql) -- nenhuma policy nova aqui,
-- nenhum teste de isolamento exigido (CLAUDE.md so pede isso para tabelas com
-- coluna client_id sob RLS; clients e a propria tabela de identidade do cliente).

ALTER TABLE clients
  ADD COLUMN metrica_primaria TEXT
    CHECK (metrica_primaria IN ('cpa','roas','cac','ticket_medio')),
  ADD COLUMN metrica_secundaria_restricao TEXT,
  ADD COLUMN meta_valor_alvo NUMERIC(12,2),
  ADD COLUMN meta_limite_toleravel NUMERIC(12,2),
  ADD COLUMN meta_prazo_dias INT,
  ADD COLUMN margem_liquida_pct NUMERIC(5,4)
    CHECK (margem_liquida_pct IS NULL OR (margem_liquida_pct > 0 AND margem_liquida_pct <= 1)),
  ADD COLUMN modo_volume BOOLEAN NOT NULL DEFAULT true;

COMMENT ON COLUMN clients.metrica_primaria IS
  'Metrica que o agente otimiza/reporta como principal (doc 16 SS16.5 item 1). NULL = ainda nao definida com o operador.';
COMMENT ON COLUMN clients.margem_liquida_pct IS
  'Informada manualmente pelo operador -- projeto nao tem CRM para derivar (doc 16 SS16.2/SS16.5). Usada para break_even_roas = 1/margem (analysis/economics.py).';
COMMENT ON COLUMN clients.modo_volume IS
  'true (default) quando nao ha sinal de qualidade de lead alem do evento de conversao configurado -- declara a limitacao explicitamente em vez de otimizar CAC real silenciosamente como se fosse volume (doc 16 SS16.5 item 4).';

INSERT INTO schema_migrations (version) VALUES (3);
