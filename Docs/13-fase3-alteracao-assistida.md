# 13 — Fase 3: Alteração Assistida (Nível 4)

> Documento novo (revisão de planejamento completo, 2026-07-31). **Esta é a primeira fase com qualquer capacidade de escrita real na Meta.** Tudo neste documento é planejamento — nada disto é implementado no MVP nem na Fase 2. Pré-requisito de entrada: Fase 2 rodando com a precisão de alerta do doc 12 §12.7 atingida.
> **Mudança de motor (2026-07-31):** tabelas desta fase convertidas para sintaxe PostgreSQL, com RLS habilitado desde a própria migration que as cria (mesmo padrão do doc 03 §3.3) — não como reforço posterior. Introduzido o role `sentinela_mcp_write`, distinto de `sentinela_mcp` (doc 03 §3.3): o servidor MCP de leitura do MVP nunca ganha privilégio de escrita em `approvals`/`execution_changes`/`automated_rules`, mesmo depois que a Fase 3 existir — só o processo de escrita (§13.2) tem esse role.

## 13.1 O que "Nível 4 — alteração assistida" significa, com precisão

Alteração assistida = o agente **prepara** mudanças estruturais novas (criar campanha/conjunto/anúncio/criativo), mas **nunca as coloca no ar**. Toda entidade criada nasce em `PAUSED`, sempre, sem exceção configurável. Ativar algo que o agente criou é um ato humano, manual, no Gerenciador de Anúncios — exatamente como qualquer outra recomendação do MVP hoje, só que agora a "preparação" inclui deixar a estrutura pronta e pausada na própria conta, em vez de só texto no relatório.

**O que NÃO está nesta fase (é Fase 4, doc 14):** pausar/ativar/ajustar orçamento de entidades **já existentes e já veiculando**. Mexer no que já está no ar e já gasta dinheiro é um risco financeiro direto — fica para a Fase 4, com tetos e rollback. A Fase 3 é estritamente sobre **coisas novas, que nascem pausadas** — o pior caso de um bug aqui é uma estrutura pausada mal configurada, que não gasta um centavo até um humano ativá-la.

## 13.2 Segundo servidor MCP — por que não estender o servidor do MVP

**[RECOMENDAÇÃO — decisão de arquitetura]** As ferramentas de escrita vivem em um **processo MCP separado** (`src/mcp_server_write/`), não dentro de `src/mcp_server/` do MVP. Razões:
1. O servidor do MVP tem uma propriedade hoje **testável e permanente**: "nenhuma ferramenta de escrita existe neste processo" (doc 02 §2.1, doc 09). Adicionar escrita ao mesmo processo destruiria essa propriedade — de agora em diante, todo auditor teria que ler o código todo para confirmar o que pode e o que não pode. Com processos separados, a pergunta "o servidor de leitura pode escrever na Meta?" continua tendo resposta estrutural (não, o binário nem importa o cliente de escrita).
2. O guard-rail G1 (cliente HTTP GET-only) do doc 07 permanece **inalterado e intocado** — ele não precisa aprender a fazer POST. Um cliente HTTP **novo e separado** (`src/meta/write_client.py`) é que ganha essa capacidade, com seu próprio conjunto de guard-rails (13.4).
3. Operacionalmente: o operador decide, sessão a sessão, se quer ter o servidor de escrita disponível (`claude_desktop_config`/equivalente aponta para os dois servidores MCP, mas nada impede rodar só o de leitura em uma sessão de auditoria pura).

## 13.3 Pré-requisitos de plataforma (a confirmar no momento de iniciar esta fase)

**[HIPÓTESE — validar na prática; políticas da Meta mudam]** Regras de acesso da Meta para `ads_management` e para operar contas de terceiros (modelo de agência) evoluem e precisam ser reconferidas no changelog/documentação oficial de developers.facebook.com quando esta fase começar de fato. Itens a verificar, não a assumir:
1. **Escopo `ads_management` no token do System User** — troca do token `ads_read`-only do MVP; requer nova concessão no Business Manager.
2. **App Review** — provavelmente necessário se o app for usado para gerenciar contas de clientes que não são administradas diretamente pelo mesmo Business Manager do desenvolvedor (modelo de agência). Se todas as contas geridas estiverem dentro do mesmo Business Manager (cliente System User já tem acesso atribuído), o requisito pode ser mais leve — **confirmar, não assumir**.
3. **Business Verification** — frequentemente exigida para permissões avançadas da Marketing API em escala; iniciar o processo (que pode levar dias/semanas) **antes** de depender dele no cronograma da Fase 3, não durante.
4. **[RECOMENDAÇÃO]** Tratar os itens 1-3 como um checklist humano de setup (mesmo padrão do doc 07 §7.2), com tempo de espera não controlável pela equipe — colocar essa incerteza no cronograma da Fase 3 como risco de prazo, não de engenharia (ver `17-matriz-riscos-consolidada.md`).

## 13.4 Ferramentas de escrita (Grupo D — novo)

Todas seguem o mesmo envelope de retorno do doc 02 (`{"ok":..., "data"/"error":...}`) e são logadas em `tool_logs` com o mesmo rigor do MVP (mesma tabela, `session_id` do servidor de escrita identificável).

### D1. `create_campaign`
Entrada: `ad_account_id`, `name`, `objective`, `buying_type`, `special_ad_categories`, `daily_budget` **ou** `lifetime_budget` (nunca ambos). **Guard-rail estrutural:** o cliente de escrita **sobrescreve `status='PAUSED'` incondicionalmente** antes de montar o payload — mesmo que o parâmetro de entrada tentasse outro valor (a ferramenta nem aceita `status` como parâmetro de entrada; não existe campo para "pedir" ativo). Retorno: `{campaign_id, status:"PAUSED"}`.

### D2. `create_adset`
Entrada: `campaign_id`, `name`, `daily_budget`/`lifetime_budget`, `bid_strategy`, `optimization_goal`, `billing_event`, `targeting` (objeto validado por pydantic, sem campos de audiência sensíveis fora do que a Marketing API já expõe), `promoted_object`. Mesmo guard-rail: `status='PAUSED'` forçado. **Teto de sanidade [HIPÓTESE — validar na prática]:** `daily_budget` proposto > 5× o `target_cpa` do cliente dispara aviso na resposta (`warnings: ["orçamento proposto muito acima do padrão do cliente — confirmar antes de ativar"]`) — não bloqueia a criação (é PAUSED, sem risco financeiro), só sinaliza para quem for revisar antes de ativar manualmente.

### D3. `create_ad` / `create_creative`
Entrada equivalente às leituras A5/A6 (doc 02), mas de escrita: monta `object_story_spec`/`asset_feed_spec`, aplica `url_tags` **sempre com UTMs no padrão do cliente** (resolve de raiz o check TRK-02 para tudo que o próprio agente cria — nunca cria um anúncio sem UTM correta). `status='PAUSED'` forçado.

### D4. `preview_change` (ferramenta de leitura híbrida, sem efeito)
Antes de qualquer `create_*`, monta e retorna o payload exato que seria enviado à Graph API, **sem enviar** — permite ao operador revisar no chat literalmente o que vai ser criado antes de autorizar. Base do fluxo de aprovação (13.5).

## 13.5 Fluxo de aprovação formal com `approval_id`

Diferente do MVP (onde a "aprovação" é o texto do operador no chat, registrado em `decisions`), a partir da Fase 3 existe um registro formal e granular por **operação de escrita individual**, porque uma única recomendação pode implicar várias chamadas `create_*`.

```sql
-- PostgreSQL (migration da Fase 3, aditiva sobre o schema do doc 03)
CREATE TABLE approvals (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  approval_id UUID NOT NULL UNIQUE,                 -- referenciado nas respostas das ferramentas D*
  recommendation_id BIGINT NOT NULL REFERENCES recommendations(id),
  client_id BIGINT NOT NULL REFERENCES clients(id),
  proposed_action VARCHAR(64) NOT NULL,             -- 'create_campaign' | 'create_adset' | ...
  proposed_payload JSONB NOT NULL,                  -- exatamente o que preview_change mostrou
  status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente','aprovado','rejeitado','expirado')),
  requested_at TIMESTAMP NOT NULL DEFAULT now(),
  decided_by VARCHAR(128),
  decided_at TIMESTAMP,
  executed_at TIMESTAMP,                             -- quando a ferramenta D* efetivamente rodou
  result JSONB                                       -- resposta da Meta, se executado
);

ALTER TABLE approvals ENABLE ROW LEVEL SECURITY;
CREATE POLICY client_isolation ON approvals
  USING (client_id = current_setting('app.client_id', true)::bigint);
GRANT SELECT, INSERT, UPDATE ON approvals TO sentinela_mcp_write;  -- role próprio do servidor MCP de escrita, §13.2
```

**Regra inegociável:** nenhuma ferramenta `create_*` executa sem um `approval_id` de status `aprovado` passado como parâmetro obrigatório. A ferramenta valida (`SELECT status FROM approvals WHERE approval_id=? AND status='aprovado'`) antes de montar a chamada à Graph API — se não encontrar, erro estruturado `APPROVAL_REQUIRED`, nunca uma tentativa silenciosa. **[RECOMENDAÇÃO]** `approvals.status='expirado'` automático após N dias (`[HIPÓTESE] N=7`) sem decisão — uma aprovação vencida não deve ser usável meses depois, quando o contexto já mudou.

**Fluxo em texto:** operador pede a mudança no chat → agente chama `preview_change` → mostra o payload exato → operador aprova no chat ("aprovo criar esse conjunto") → agente registra em `approvals` (`status='aprovado'`, `decided_by`) → só então chama `create_adset` passando o `approval_id` → resultado grava em `approvals.result` e `executed_at`.

## 13.6 O que esta fase deliberadamente não resolve

Ativação da estrutura criada continua **manual, no Gerenciador de Anúncios**, exatamente como o MVP já pede para tudo. A Fase 3 não adiciona uma ferramenta `activate_*` — essa só existe na Fase 4 (doc 14), junto com tetos financeiros e idempotência, porque ativar é o momento em que dinheiro passa a ser gasto de verdade.

## 13.7 Critério de avanço para a Fase 4

- Pré-requisitos de plataforma (13.3) confirmados e concedidos (não "em análise").
- Pelo menos 4-6 semanas de Fase 3 em uso real, com um volume razoável de estruturas criadas via `create_*` e ativadas manualmente pelo operador, **sem nenhum incidente** de estrutura criada ativa por engano (deveria ser estruturalmente impossível, mas o critério de avanço exige a prova empírica, não só a garantia de design).
- Auditoria dos logs de `approvals`: 100% das execuções de `create_*` têm um `approval_id` de status `aprovado` correspondente, sem exceção — se houver uma única exceção, a causa precisa ser corrigida antes de avançar, não só anotada como risco conhecido.
