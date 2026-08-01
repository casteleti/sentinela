# 15 — Fase 5: Automação de Baixo Risco

> **Mudança de motor (2026-07-31):** `automated_rules` (§15.3) convertida para PostgreSQL; permanece sem RLS por ser tabela global (mesmo raciocínio de `clients`/`ad_accounts`, doc 03 §3.2), não dado de um cliente específico.

> Documento novo (revisão de planejamento completo, 2026-07-31). Não é um "Nível 6" novo além dos 6 descritos na visão estratégica — é a **maturidade operacional do Nível 5** (execução controlada, doc 14): o mesmo tipo de ação, para um subconjunto estreito e comprovado de regras, passando a rodar sem esperar aprovação item a item. Pré-requisito: critério de avanço da Fase 4 (doc 14 §14.8) cumprido.

## 15.1 O que muda — e o que continua igual

Continua igual: os tetos financeiros de código (doc 14 §14.3), a trilha de auditoria (`execution_changes`), a reversibilidade, o kill-switch. O que muda é que, para um conjunto **explicitamente elegível** de regras, a etapa "esperar o operador aprovar no chat" deixa de ser síncrona — a ação executa, é logada, e aparece no relatório diário (15.5); o operador revisa depois, não antes.

**Isto não é "o agente decide sozinho o que fazer".** É "regras específicas, já validadas manualmente dezenas de vezes, com resultado consistentemente bom, deixam de precisar de um humano clicar 'aprovo' a cada ocorrência — mas continuam sendo as mesmas regras, com os mesmos tetos, com o mesmo log."

## 15.2 Critério de elegibilidade de uma regra para automação

Uma regra (par `check_id` + `proposed_action`) só se torna elegível quando **todas** as condições abaixo são verdadeiras — verificação feita por query sobre o histórico real (`decisions`, `executions`, `execution_changes`), não por avaliação subjetiva:

1. **Volume mínimo de aprovações manuais anteriores:** **[HIPÓTESE — validar na prática]** ≥10 ocorrências da mesma regra, aprovadas manualmente (`decisions.decision='aprovada'`) em contas/períodos diferentes (não a mesma campanha 10 vezes).
2. **Resultado consistente:** das execuções correspondentes, ≥90% **[HIPÓTESE]** têm `executions.outcome='hipotese_confirmada'` — nunca `hipotese_refutada` acima de 1 em 10.
3. **Risco estruturalmente baixo:** a ação em si é de alta reversibilidade e baixo impacto financeiro por ocorrência — na prática, isso restringe a lista inicial de candidatas a **pausar entidades com fadiga/baixa entrega comprovada** (ex.: check CRE-01/CRE-04, ação `pause_entity`). **Ajustes de orçamento (`update_budget`) e qualquer `create_*`/`activate_entity` nunca são elegíveis nesta fase** — são excluídos por definição, não por falta histórica de dados, porque o custo de um erro é maior e menos reversível na prática (orçamento já gasto não volta; uma entidade pausada por engano só perde tempo, não dinheiro).
4. **Sign-off humano documentado**, não automático — mesmo cumprindo 1-3, uma regra não vira automática sozinha; um humano revisa o histórico e assina a promoção, registrada com justificativa (mesmo espírito do changelog do checklist, doc 04 §4.5).

## 15.3 Registro das regras automáticas

```sql
-- PostgreSQL (migration da Fase 5, aditiva). Tabela GLOBAL (como clients/ad_accounts,
-- doc 03 §3.2) — uma regra promovida a automática vale para o padrão check_id+ação em
-- qualquer cliente elegível, não é dado de um cliente específico; por isso SEM RLS,
-- mesmo raciocínio que exclui clients/ad_accounts da RLS no doc 03.
CREATE TABLE automated_rules (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  check_id VARCHAR(16) NOT NULL,
  proposed_action VARCHAR(64) NOT NULL,           -- hoje, na prática: 'pause_entity'
  criteria JSONB NOT NULL,                         -- thresholds específicos desta regra (mesma disciplina do doc04)
  backtest_summary JSONB NOT NULL,                 -- {n_amostras, pct_confirmado, periodo_avaliado}
  approved_by VARCHAR(128) NOT NULL,               -- sign-off humano, nunca "sistema"
  approved_at TIMESTAMP NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  revalidate_after DATE NOT NULL,                  -- mesmo princípio de learnings.revalidate_after (doc 03)
  suspended_at TIMESTAMP,
  suspended_reason VARCHAR(255)
);
GRANT SELECT, INSERT, UPDATE ON automated_rules TO sentinela_mcp_write;  -- role da Fase 3, doc 13 §13.2
```

**Revalidação obrigatória, falha segura por padrão:** se `revalidate_after < hoje` e ninguém revisou, a regra **suspende automaticamente** (`active=FALSE`, `suspended_reason='revalidacao_vencida'`) — o padrão de segurança é "para de automatizar" na dúvida, nunca "continua automatizando até alguém notar". Reativar exige novo sign-off humano, com o histórico recente reconferido (não é um clique de reautorizar sem olhar).

## 15.4 Kill-switch automático (evolução do kill-switch manual da Fase 4)

Além do `WRITE_TOOLS_ENABLED` manual (doc 14 §14.7), a Fase 5 adiciona um kill-switch **acionado pelo próprio sistema de monitoramento** (doc 12, `scripts/monitor_daily.py` estendido):

- Se, numa janela móvel de 7 dias, a taxa de `hipotese_refutada` das execuções automáticas ultrapassar um limiar (**[HIPÓTESE] >15%**), o script seta `automated_rules.active=FALSE` para a regra afetada (não para todas — suspensão granular por regra) e cria um `alerts` (doc 12) de severidade `critico` explicando o motivo.
- **Nunca se auto-reativa.** Um kill-switch que liga sozinho de novo não é um kill-switch, é um adiamento do problema — reativação é sempre sign-off humano (15.2, item 4), revisando o que causou a suspensão.
- **[RECOMENDAÇÃO]** Esse mesmo mecanismo de monitoramento contínuo é a razão pela qual a Fase 2 (doc 12) precisa existir e estar madura antes da Fase 5: automação sem monitoramento contínuo rodando é automação sem freio.

## 15.5 Relatório diário do que foi feito

Toda execução automática (`execution_changes` com `source='automatico'` — mesmo padrão de coluna já usado em `diagnoses`/`recommendations`, doc 12 §12.4) entra em um resumo diário, gerado pelo mesmo `scripts/monitor_daily.py`:
- Uma linha por ação: entidade, regra (`check_id`), o que mudou (`before`→`after`), horário.
- Publicado como (a) novo card no dashboard (doc 11), rota `/automacao/hoje`, e (b) opcionalmente um arquivo `reports/automacao_<data>.md`, mesmo padrão dos relatórios de auditoria — para ficar no histórico versionável, não só na tela.
- **[RECOMENDAÇÃO]** o operador revisa este resumo como parte da rotina diária — não é uma leitura opcional "se sobrar tempo"; é o contrapeso de não ter aprovado item a item.

## 15.6 O que esta fase deliberadamente nunca fará

Independentemente de quanto histórico se acumule, permanecem **fora do escopo de automação sem aprovação por item**, por definição (não por falta de dados que um dia justifiquem revisar isso):
- Qualquer `create_*` (Fase 3) — criar sempre passa por aprovação, mesmo pausado.
- `activate_entity` — ligar algo que estava desligado é sempre uma decisão humana.
- `update_budget` — qualquer mudança de orçamento, em qualquer direção, sempre por aprovação item a item (Fase 4).
- Ações envolvendo mais de uma entidade em cascata (ex.: "pausar todos os conjuntos de uma campanha") — automação nesta fase é sempre de **1 entidade por vez**, nunca em lote, para limitar o raio de um erro.
