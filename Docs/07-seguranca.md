# 07 — Segurança e Credenciais

> **Mudança de motor (2026-07-31, mesma sessão):** `.env.example` (§7.1) atualizado para PostgreSQL — dois roles de aplicação (`sentinela_mcp`, `sentinela_dashboard`) desde o dia 1, não mais um usuário único (`root`) com privilégio total. Isso substitui a nota anterior sobre "root sem senha aceito no MVP" — com Postgres, usar o superusuário (`postgres`) anularia a RLS (doc 03 §3.3), então os roles dedicados deixam de ser uma recomendação futura e viram parte do setup inicial.

> **Consolidação (auditoria de prontidão, 2026-07-31):** `META_API_VERSION` deixa de ser um placeholder de exemplo e passa a ter um valor concreto (`v25.0`, verificado por busca — doc 02 §2.0); contrato de `scripts/seed.py` (§7.2b) reescrito no mesmo formato de tabela de parâmetros usado nas ferramentas MCP (doc 02); mini-ADR sobre o MCP oficial da Meta (`mcp.facebook.com/ads`) registrada em §7.6.

## 7.1 Variáveis de ambiente / secrets (`.env.example`)

```bash
# ── Meta ─────────────────────────────────────────────
META_API_VERSION=v25.0            # fixada e verificada em 2026-07-31 (doc 02 §2.0); reconfirmar no dia 1 do dev
META_SYSTEM_USER_TOKEN=           # System User, escopo ads_read APENAS — criado por humano
# (sem app_secret no MVP: chamadas somente leitura com token de SU; se adotar
#  appsecret_proof no futuro, adicionar META_APP_SECRET aqui, nunca no código)

# ── GA4 ──────────────────────────────────────────────
GOOGLE_APPLICATION_CREDENTIALS=./secrets/ga4-service-account.json   # fora do git

# ── Banco (PostgreSQL 18 local via Laragon) ──────────
DATABASE_URL_MCP=postgresql+psycopg://sentinela_mcp:@127.0.0.1:5432/sentinela        # role sujeito a RLS (doc 03 §3.3)
DATABASE_URL_DASHBOARD=postgresql+psycopg://sentinela_dashboard:@127.0.0.1:5432/sentinela  # role BYPASSRLS, só SELECT
DATABASE_URL_MIGRATE=postgresql+psycopg://postgres:@127.0.0.1:5432/sentinela         # superusuário; só scripts/migrate.py usa esta
# senha vazia funciona localmente porque pg_hba.conf está em modo "trust" para 127.0.0.1;
# os roles já nascem com PASSWORD definida (doc 03 §3.3) para a migração a Supabase (doc 03 §3.4)
# não exigir recriar credenciais — só preencher a senha real nesta variável na hora.

# ── Dashboard (NOVO — somente leitura, doc 11) ───────
DASHBOARD_HOST=127.0.0.1          # nunca 0.0.0.0 no MVP — sem exposição de rede
DASHBOARD_PORT=8000
# O dashboard conecta com DATABASE_URL_DASHBOARD (role sentinela_dashboard) — a garantia
# de "somente leitura" agora é DUPLA: banco (só SELECT concedido, doc 03 §3.3) + código
# (nenhuma rota de escrita existe, testada em doc 09); ver doc 11 §11.5.

# ── Operação ─────────────────────────────────────────
OPERATOR_NAME=                    # gravado em decisions.decided_by / executions.executed_by
LOG_LEVEL=INFO
```

Regras: `.env` e `secrets/` no `.gitignore` desde o commit 1; permissões `600`; token nunca aparece em log (`params_redacted` remove qualquer chave contendo `token|secret|credential`); nenhuma ferramenta MCP retorna configuração; **o processo do dashboard nunca lê `META_SYSTEM_USER_TOKEN` nem `GOOGLE_APPLICATION_CREDENTIALS`** — só precisa de `DATABASE_URL_DASHBOARD`, o que é verificável revisando os imports de `src/dashboard/`.

## 7.2 Checklist humano × código

**Criado manualmente por humano (uma vez):**
1. App em developers.facebook.com (tipo Business), associado ao Business Manager. Modo de desenvolvimento é suficiente — uso interno, usuários com papel no app (planejamento §7.1).
2. System User no Business Manager → atribuir as contas de anúncio (acesso de *análise/leitura*) → gerar token com **somente `ads_read`** (+ `business_management` apenas se necessário para listar contas; testar sem primeiro). Guardar direto no `.env`.
3. Projeto GCP + service account + chave JSON; acesso Viewer nas propriedades GA4 (doc 05).
4. Preencher `clients` e `ad_accounts` (script `scripts/seed.py` interativo).
5. Rotação: recriar o token a cada 90 dias **[RECOMENDAÇÃO]**; revogação testada 1× (saber o caminho antes de precisar).

**O código apenas consome:** os dois segredos via env; nunca cria apps, tokens ou permissões; nunca orienta a colar token na conversa.

## 7.2b Contrato de `scripts/seed.py`

**Propósito:** cadastro inicial (e manutenção pontual) de `clients` e `ad_accounts` sem exigir que o operador escreva SQL manualmente. É um script de linha de comando, interativo ou não-interativo, rodado **fora** da sessão do Claude Code (não é ferramenta MCP — não grava em `tool_logs`, mas loga em stdout tudo o que faz, no mesmo espírito de auditabilidade do G5, doc 07 §7.3).

**Modo 1 — interativo** (`python scripts/seed.py`, sem argumentos): pergunta campo a campo, na ordem da tabela de parâmetros abaixo, mostrando o default entre colchetes quando existir.

**Modo 2 — não-interativo** (todos os parâmetros via flag, para reexecução/documentação de setup):

| Parâmetro (flag) | Tipo | Obrig. | Default | Validação |
|---|---|---|---|---|
| `--client-slug` | str | sim | — | `^[a-z0-9-]{2,64}$`; deve ser único em `clients.slug` |
| `--name` | str | sim | — | não vazio, ≤255 chars |
| `--primary-event` | str | não | `purchase` | aceita qualquer string (a Meta permite eventos customizados); lista de sugestão exibida no modo interativo: `purchase`, `lead`, `complete_registration`, `add_to_cart` |
| `--target-cpa` | decimal | não | `NULL` | > 0 se informado |
| `--target-roas` | decimal | não | `NULL` | > 0 se informado |
| `--notes` | str | não | `NULL` | texto livre |
| `--ga4-property-id` | str | não | `NULL` | numérico (`^\d+$`); grava em `clients.ga4_property_id` — valor **padrão** do cliente (doc 05 §5.1b) |
| `--ad-account` | str, repetível | sim (≥1) | — | `^act_\d+$`; cada ocorrência cria/vincula uma linha em `ad_accounts` |
| `--ad-account-ga4-override` | str `"<ad_account_id>:<property_id>"`, repetível | não | `NULL` | só aceito se o `ad_account_id` referenciado já tiver sido passado em `--ad-account` na mesma chamada; grava em `ad_accounts.ga4_property_id` (override, doc 05 §5.1b) |
| `--update` | flag (booleano) | não | `false` | obrigatório para sobrescrever um `client_slug` já existente; sem essa flag, `slug` duplicado é erro, não overwrite silencioso |

**Regras de validação e idempotência:**
- Se `--client-slug` já existe e `--update` não foi passado (modo não-interativo) → erro `CLIENT_ALREADY_EXISTS`, processo encerra sem alterar nada. No modo interativo, pergunta ao operador antes de decidir.
- Com `--update`, o script só sobrescreve os campos explicitamente passados nesta chamada — campos omitidos preservam o valor atual (nunca reseta para `NULL` por omissão).
- `--ad-account` repetido com um `ad_account_id` já vinculado a **outro** cliente → erro `AD_ACCOUNT_ALREADY_LINKED` (uma conta Meta não pode pertencer a dois clientes ao mesmo tempo — viola a segregação por `client_id`, doc 02 §2.0).
- **Nunca pede token ou credencial** — isso é sempre `.env`, nunca argumento de `seed.py` nem pergunta interativa; o script nem importa `src/meta/client.py`/`src/ga4/client.py`.

**Formato de saída (stdout, e valor de retorno se chamado como função de teste):**
```json
{
  "ok": true,
  "data": {
    "client_id": 7,
    "slug": "acme",
    "name": "Acme Ltda",
    "ad_accounts": ["act_123456", "act_789012"],
    "created": true
  },
  "meta": {"executed_at": "...", "mode": "nao_interativo"}
}
```
Mesmo envelope `{"ok":..., "data"/"error":...}` usado pelas ferramentas MCP (doc 02 §2.0) — consistência deliberada, embora `seed.py` não seja uma ferramenta MCP.

**[RECOMENDAÇÃO]** `seed.py` é o único lugar do sistema, além de migrations, com permissão de `INSERT`/`UPDATE` direto em `clients`/`ad_accounts` fora do fluxo do MCP — por isso não deve crescer para cobrir outras tabelas (diagnósticos, recomendações, decisões continuam exclusivamente via ferramentas MCP, nunca via script avulso).

## 7.3 Guard-rails contra escrita (defesa em profundidade — 5 camadas)

**G1 — Cliente HTTP GET-only (a camada dura).** `src/meta/client.py` não expõe métodos de escrita:
```python
class MetaReadOnlyClient:
    _ALLOWED_METHOD = "GET"
    def request(self, method: str, path: str, params: dict) -> dict:
        if method.upper() != self._ALLOWED_METHOD:
            raise WriteAttemptBlocked(f"Método {method} proibido no MVP (Fase 1, somente leitura).")
        if any(k in params for k in ("method",)):   # Graph API aceita method override via param
            raise WriteAttemptBlocked("Override de método via parâmetro bloqueado.")
        ...
```
Inclui bloqueio do override `?method=post` da Graph API e recusa de `batch` (batch permite embutir métodos). Teste dedicado em doc 09.

**G2 — Permissão da plataforma.** Token só com `ads_read`: mesmo que G1 falhe, a Meta recusa escrita (erro de permissão). Verificação no boot: `GET /me/permissions` → se `ads_management` presente, o servidor **recusa iniciar** com mensagem para regenerar o token.

**G3 — Superfície MCP.** Não existem ferramentas de escrita na Meta (doc 02, §2.1); não existe ferramenta de request arbitrário.

**G4 — Comportamento.** Regra 1 do `CLAUDE.md`: pedido de escrita → recusar e oferecer preparação como texto para execução manual.

**G5 — Auditabilidade.** `tool_logs` de tudo + log do cliente HTTP (método, path sem token, status). Verificação trivial pós-MVP: `SELECT` por qualquer tentativa `WriteAttemptBlocked`.

**[INFERÊNCIA]** G1+G2 juntas tornam a escrita acidental tecnicamente impossível, não apenas improibida — condição exigida pelo planejamento (§18) para o MVP.

## 7.4 Limites que permanecem manuais (aceitos no MVP)
Máquina do operador como perímetro (disco criptografado recomendado); um único operador (multiusuário/RBAC → migração Supabase); LGPD: dados no banco limitam-se a dados de negócio e agregados de anúncio — nenhum dado pessoal de audiência (planejamento §12.2); retenção conforme §18 do planejamento. **Postgres local em modo `trust`** (autenticação sem senha para conexões de `127.0.0.1`, doc 03 §3.3): aceito enquanto (a) o bind for só local, (b) houver um único operador — os roles `sentinela_mcp`/`sentinela_dashboard` já existem com privilégio mínimo desde o dia 1 (diferente do plano MySQL anterior, que adiava isso para a Fase 3), então a única coisa que muda ao sair do MVP é a senha passar a ser exigida (migração a Supabase, doc 03 §3.4), não a criação de roles novos.

## 7.5 Superfície do dashboard — por que não é um guard-rail novo nem um risco novo relevante

O dashboard (doc 11) é deliberadamente **fraco em capacidades**, o que é a própria mitigação:
- Roda em processo separado do MCP; não compartilha memória nem sessão com o Claude.
- Não importa `src/meta/client.py` nem `src/ga4/client.py` — não tem como chamar APIs externas mesmo que alguém tentasse.
- Não lê `.env` além de `DATABASE_URL`/`DASHBOARD_HOST`/`DASHBOARD_PORT`.
- Toda rota é `GET`; **teste obrigatório** (doc 09) varre `src/dashboard/routers/` e falha a suíte se encontrar qualquer handler `POST`/`PUT`/`PATCH`/`DELETE` registrado — mesmo espírito do guard-rail G1, aplicado ao dashboard em vez de ao cliente Meta.
- Bind só em `127.0.0.1`: mesmo que o dashboard tivesse um bug, não está acessível fora da máquina do operador.

**[INFERÊNCIA]** Como o dashboard não escreve em lugar nenhum e não guarda segredo nenhum, o pior cenário realista de uma falha nele é vazamento de dados de negócio do próprio operador para... o próprio operador — ou seja, o risco residual é próximo de zero enquanto essas quatro propriedades se mantiverem verdadeiras. Se o dashboard um dia ganhar autenticação multiusuário (doc 16, escala 10→100 clientes) ou qualquer rota de escrita, esta seção precisa ser reaberta e o dashboard passa a exigir os mesmos guard-rails G1-G5 do MCP.

## 7.6 Mini-ADR — MCP oficial da Meta (`mcp.facebook.com/ads`): não adotar agora

**Contexto [FATO — verificado por busca em 2026-07-31, ver fontes ao fim desta seção]:** a Meta lançou em 29/04/2026 um servidor MCP oficial em `mcp.facebook.com/ads`, com 29 ferramentas cobrindo relatórios, gestão de campanhas, catálogo e diagnóstico de sinal, autenticado via OAuth do Meta Business, com clientes oficialmente suportados incluindo o Claude. O rollout é **gradual e por conta** — contas menores/mais novas podem não ter acesso ainda, o rollout difere entre contas do mesmo Business Manager, e não existe forma de forçar a liberação. As ferramentas de escrita dão **acesso total de leitura/escrita à conta ao vivo, sem desfazer, sem modo rascunho e sem tela de confirmação**.

**Alternativas consideradas:**
1. Substituir o `MetaReadOnlyClient` próprio (doc 02/07) pelo MCP oficial, usado só para as ferramentas de leitura.
2. Adotar o MCP oficial como o servidor de escrita das Fases 3-5 (docs 13-14), em vez de construir `src/mcp_server_write/` do zero.
3. Não adotar agora — manter o cliente HTTP e os servidores MCP próprios como estão especificados, reavaliando sob condições específicas.

**Decisão: (3) — não adotar agora, nem para leitura nem para escrita.**

**Justificativa:**
- **Para leitura (substituiria o Grupo A/B do doc 02):** mesmo usando só as ferramentas de leitura do MCP oficial, o Sentinela ainda precisaria da mesma camada de normalização (`normalize.py`), do mesmo schema de versionamento por snapshot (`entity_snapshots`) e do mesmo checklist (doc 04) — ou seja, a "economia" de não escrever `MetaReadOnlyClient` é real, mas pequena frente ao resto do sistema, e custaria a perda de uma propriedade hoje central: o guard-rail G1 (doc 07 §7.3) é auditável porque **o código é nosso** — sabemos, por leitura direta, que ele só faz GET. Um servidor de terceiros com ferramentas de escrita embutidas não oferece essa garantia de leitura de código; confiaríamos na palavra da documentação da Meta sobre o que cada ferramenta faz, não em um cliente que literalmente não sabe fazer POST.
- **Para escrita (substituiria os docs 13-14):** o MCP oficial dá escrita completa **sem confirmação, sem rascunho e sem desfazer** — exatamente o oposto do desenho das Fases 3-5 (criar sempre em `PAUSED`, `approval_id` obrigatório, tetos em código, idempotência, rollback). Usar o MCP oficial diretamente do chat jogaria fora toda a camada de segurança dos docs 13/14. Seria tecnicamente possível **envolver** as ferramentas de escrita do MCP oficial atrás do nosso próprio gate de aprovação (nosso servidor de escrita chamaria o MCP oficial como um cliente interno, em vez de chamar `httpx` direto na Graph API) — mas isso trocaria uma dependência que controlamos (nosso `write_client.py`, doc 13 §13.2) por uma que não controlamos (disponibilidade, preço e comportamento do MCP oficial, hoje "grátis em beta").
- **Rollout parcial é, sozinho, desqualificante para o MVP:** o sistema precisa funcionar para qualquer conta cadastrada via `scripts/seed.py` (doc 07 §7.2b), não só para as que a Meta já liberou. Depender de um recurso que pode simplesmente não estar disponível para a conta de um cliente específico introduziria uma falha de sistema fora do nosso controle e sem alternativa.

**Condição de reavaliação (gatilho explícito, não "nunca mais"):**
- Rollout deixar de ser parcial (disponível para qualquer conta, documentado como estável, não mais "beta"); **e**
- Ao chegar na Fase 3 (doc 13), avaliar concretamente se envolver as ferramentas de escrita do MCP oficial atrás do nosso `approval_id` (em vez de `httpx` direto) reduz esforço de manutenção sem abrir mão de nenhuma garantia dos docs 13/14 — essa é uma decisão a **retomar na Fase 3**, não a descartar para sempre agora.
- Termos de uso/preço se estabilizarem (hoje gratuito em beta pode mudar sem aviso longo).

**Fontes:** [Meta Ads MCP: Meta's Official Server, 29 Tools](https://www.usecarly.com/blog/meta-ads-mcp/) · [mcp.facebook.com/ads: Set Up the Official Meta MCP (2026)](https://adadvisor.ai/blog/mcp-facebook-com-ads-official-meta-setup) · [Meta Ads MCP Not Enabled? Fixing is_ads_mcp_enabled: false](https://theadspend.com/blog/meta-ads-mcp-not-enabled)
