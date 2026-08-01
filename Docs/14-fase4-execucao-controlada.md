# 14 — Fase 4: Execução Controlada (Nível 5)

> Documento novo (revisão de planejamento completo, 2026-07-31). Esta é a fase em que o agente passa a mexer em entidades **já existentes e já veiculando** — o primeiro momento em que uma ação do agente pode, de fato, mudar quanto dinheiro está sendo gasto agora. Pré-requisito: critério de avanço da Fase 3 (doc 13 §13.7) cumprido.
> **Mudança de motor (2026-07-31):** `execution_changes` (§14.5) convertida para PostgreSQL, com `client_id` denormalizado e RLS habilitado desde a migration (mesmo padrão dos docs 03/13).

## 14.1 Escopo do Nível 5

Ferramentas novas (Grupo E, no mesmo servidor MCP de escrita da Fase 3, `src/mcp_server_write/`):

### E1. `pause_entity`
Entrada: `entity_type` (campaign/adset/ad), `entity_id`, `approval_id`. Efeito: `status=PAUSED` na entidade. Sempre reversível (14.5).

### E2. `activate_entity`
Entrada: idêntica a E1. Efeito: `status=ACTIVE`. **É esta ferramenta, não as da Fase 3, que liga pela primeira vez algo que o agente criou pausado** — a fronteira entre Fase 3 e Fase 4 é exatamente aqui.

### E3. `update_budget`
Entrada: `entity_type` (campaign/adset), `entity_id`, `new_daily_budget` **ou** `new_lifetime_budget`, `approval_id`. Sujeito aos tetos financeiros de código (14.3) — a ferramenta **recusa** antes de chamar a Graph API se o teto for violado, independentemente do que o `approval_id` autorizou (o teto de código é um limite superior que nenhuma aprovação humana no chat consegue contornar sem mudar o arquivo de configuração via PR — 14.3).

Todas retornam o estado anterior e o novo no envelope de resposta (`{"data": {"before": {...}, "after": {...}}}`) — nunca só "ok".

## 14.2 Aprovação por item (reaproveita `approvals` da Fase 3)

Mesmo mecanismo do doc 13 §13.5: nenhuma ferramenta E* roda sem `approval_id` de status `aprovado`. A diferença é que, aqui, `preview_change` (D4) precisa mostrar não só o payload, mas o **impacto financeiro esperado** — para `update_budget`, calcula e mostra `delta_absoluto` e `delta_percentual` frente ao orçamento atual, para o operador aprovar com o número na frente, não só a intenção.

## 14.3 Tetos financeiros — no código, nunca no prompt

**Princípio central desta fase, não negociável:** os tetos vivem em um arquivo de configuração versionado (`config/tetos_execucao.yaml`), lido pelo código da ferramenta antes de qualquer chamada de escrita — **o modelo não tem como alterar, contornar ou "convencer" o sistema a ignorar um teto**, porque o teto não é uma instrução em prompt, é uma condição `if` no código da ferramenta.

```yaml
# config/tetos_execucao.yaml — mudança exige PR humano, igual ao checklist (doc 04)
version: 1
tetos_globais:
  max_variacao_orcamento_pct_por_acao: 0.50    # [HIPÓTESE] não pode dobrar/reduzir à metade em 1 ação
  max_orcamento_diario_absoluto: null           # [HIPÓTESE] null = sem teto global; usar teto por cliente
  max_acoes_escrita_por_dia_por_cliente: 5      # [HIPÓTESE] trava de "excesso de atividade" — ver §14.7
tetos_por_cliente:
  # override opcional; ausente = usa o global
  # slug: { max_orcamento_diario_absoluto: 500.00 }
```

Regras de aplicação:
- `update_budget`: se `abs(new-old)/old > max_variacao_orcamento_pct_por_acao`, a ferramenta recusa com `{"ok": false, "error": {"code": "TETO_EXCEDIDO", "retryable": false}}` — a saída sugerida no erro é "proponha a mudança em incrementos menores, uma aprovação por incremento" (nunca a ferramenta se auto-ajusta para "chegar perto" do teto).
- `max_acoes_escrita_por_dia_por_cliente`: contabiliza `E1+E2+E3` executadas no dia corrente por `client_id`; ao atingir o teto, novas execuções recusam mesmo com `approval_id` válido — proteção contra um loop de raciocínio do modelo (ou um operador distraído aprovando em série) gerar uma sequência de mudanças maior do que qualquer humano revisaria com atenção.
- **[RECOMENDAÇÃO]** o arquivo é versionado no mesmo repositório, mudanças exigem PR com justificativa — mesmo padrão de disciplina do `checklists/auditoria_v1.yaml` (doc 04), propositalmente, para que subir um teto nunca seja um ato trivial de uma sessão de chat.

## 14.4 Idempotência

Toda chamada de E1-E3 carrega o `approval_id` como chave de idempotência — antes de chamar a Graph API, a ferramenta verifica `approvals.executed_at`:
- Se `NULL`: executa, grava `result` e `executed_at`.
- Se já preenchido: **não repete a chamada à Meta**; retorna o `result` já gravado, com uma flag `{"meta": {"replayed": true}}`. Isso cobre o caso de retry de rede/timeout do lado do cliente MCP sem risco de aplicar a mesma mudança duas vezes (ex.: pausar algo que já está pausado não é grave, mas ajustar orçamento duas vezes por causa de um retry seria).
- **[FATO]** A própria Graph API já é razoavelmente idempotente para `status=PAUSED`/`ACTIVE` (aplicar duas vezes o mesmo status não duplica efeito), mas `update_budget` não é — daí a chave de idempotência ser tratada no nosso lado, não assumida da API externa.

## 14.5 Rollback

```sql
-- PostgreSQL (migration da Fase 4, aditiva)
CREATE TABLE execution_changes (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  approval_id UUID NOT NULL,
  client_id BIGINT NOT NULL REFERENCES clients(id),   -- denormalizado a partir de approvals.client_id (RLS uniforme, doc 03 §3.2)
  entity_type TEXT NOT NULL CHECK (entity_type IN ('campaign','adset','ad')),
  entity_id VARCHAR(32) NOT NULL,
  field_changed VARCHAR(32) NOT NULL,        -- 'status' | 'daily_budget' | 'lifetime_budget'
  previous_value VARCHAR(64) NOT NULL,
  new_value VARCHAR(64) NOT NULL,
  changed_at TIMESTAMP NOT NULL DEFAULT now(),
  rolled_back_at TIMESTAMP,
  rollback_approval_id UUID                  -- toda reversão também passa por aprovação (14.2)
);
CREATE INDEX ix_exec_changes_entity ON execution_changes (entity_type, entity_id, changed_at);

ALTER TABLE execution_changes ENABLE ROW LEVEL SECURITY;
CREATE POLICY client_isolation ON execution_changes
  USING (client_id = current_setting('app.client_id', true)::bigint);
GRANT SELECT, INSERT, UPDATE ON execution_changes TO sentinela_mcp_write;  -- role da Fase 3, doc 13 §13.2
```

### E4. `rollback_change`
Entrada: `execution_change_id`, `approval_id` (uma nova aprovação, especificamente para a reversão — reverter não é "de graça" só porque a mudança original foi aprovada). Efeito: reaplica `previous_value` ao campo indicado, via a mesma ferramenta E1/E2/E3 internamente.

**[HIPÓTESE — validar na prática]** Janela de rollback: `rollback_change` recusa se `changed_at` for anterior a 72h — depois desse prazo, é provável que outras mudanças (manuais, no Gerenciador, ou de outra recomendação) já tenham acontecido em cima do estado, e "voltar" ao valor antigo pode desfazer trabalho legítimo não rastreado pelo sistema. Passado esse prazo, a correção é uma nova ação normal (`update_budget`/`pause_entity`), não um rollback.

## 14.6 Trilha de auditoria

`tool_logs` (chamada) + `approvals` (autorização) + `execution_changes` (o que mudou, de onde para onde) formam a cadeia completa: **toda mudança em uma conta Meta feita pelo agente é reconstruível** — quem pediu, o que foi aprovado, o que a Meta confirmou, e se foi revertida. Isso responde, por design, à pergunta que uma auditoria externa (ou o próprio operador, meses depois) faria: "o que este agente já mudou nesta conta, alguma vez?".

## 14.7 Kill-switch manual (antecipando a necessidade, versão simples desta fase)

`WRITE_TOOLS_ENABLED` em `.env` do servidor de escrita, checado no boot **e a cada chamada** (não só no boot, para permitir desligar em tempo real trocando a variável e reiniciando o processo — aceitável nesta fase; um kill-switch que não exige reiniciar processo é o da Fase 5, doc 15, mais sofisticado por ser automático). Se `false`, toda ferramenta E* (e D* da Fase 3) retorna `{"ok": false, "error": {"code": "WRITE_DISABLED"}}` sem tentar nada. **[RECOMENDAÇÃO]** este é o primeiro recurso do operador se algo parecer errado — desligar é uma linha no `.env`, não um redeploy.

## 14.8 Critério de avanço para a Fase 5

- **4 semanas consecutivas sem incidente**, onde "incidente" é definido precisamente (não subjetivamente) como qualquer um de:
  - Execução de E1-E3 sem `approval_id` aprovado correspondente (deveria ser estruturalmente impossível; a métrica é a prova).
  - Violação de teto do `config/tetos_execucao.yaml` que chegou a executar (deveria ser sempre recusada antes).
  - `rollback_change` usado para corrigir um **erro do sistema** (não uma mudança de estratégia do operador) — reverter porque o operador mudou de ideia não conta como incidente; reverter porque a ferramenta aplicou algo diferente do aprovado, conta.
- Auditoria completa de `execution_changes` das 4 semanas revisável e sem lacunas (todo `entity_id` alterado tem uma linha correspondente).
- Volume mínimo de uso real no período — **[HIPÓTESE]** pelo menos 10 execuções de E1-E3 no total, para o critério "sem incidente" não ser vácuo por falta de uso.
