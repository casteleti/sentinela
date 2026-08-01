# 05 — Integração de Tracking (GA4)

> **Mudanças em relação à versão anterior (revisão de planejamento completo, 2026-07-31):** `clients.ga4_property_id` deixa de ser "via `notes` ou coluna futura" (pendência sinalizada na leitura de compreensão do projeto) e passa a ser **coluna própria**, já criada na migration `001_init.sql` (ver `03-schema-banco.md` §3.2). `ga4_metrics_daily` ganha DDL completo na migration `002_ga4.sql` (antes só citada em prosa, nunca definida em SQL).
> **Consolidação (auditoria de prontidão, 2026-07-31):** a modelagem de `ga4_property_id` estava decidida pela metade — coluna criada em `clients`, mas o caso de um cliente com contas Meta em propriedades GA4 diferentes (multi-país/multi-marca) ficava sem resposta. Resolvido abaixo (§5.1b) com uma coluna de override em `ad_accounts`, sem precisar de tabela de mapeamento nova.

Escopo (herdado do planejamento, seção 14): **somente leitura e diagnóstico por dados**. Nenhuma escrita em GA4/GTM; nenhuma implementação de tracking no MVP.

## 5.1 Autenticação recomendada

**[RECOMENDAÇÃO — Service Account]**
1. Humano cria um projeto no Google Cloud, habilita a **Google Analytics Data API**, cria uma **service account** e baixa a chave JSON.
2. Humano adiciona o e-mail da service account como **Leitor (Viewer)** na propriedade GA4 do cliente (Admin → Property access management).
3. O código consome apenas `GOOGLE_APPLICATION_CREDENTIALS` (caminho do JSON) — padrão da biblioteca `google-analytics-data` (Python).

Justificativa: service account não expira como OAuth de usuário, não exige fluxo de navegador, e a concessão de acesso é feita **pelo cliente**, propriedade a propriedade — princípio do menor privilégio e trilha clara de quem deu acesso a quê. `clients.ga4_property_id` (coluna própria, `03-schema-banco.md` §3.2) guarda a propriedade GA4 padrão de cada cliente.

## 5.1b Resolução definitiva do modelo 1:N (cliente com múltiplas propriedades GA4)

**[DECISÃO — resolve pendência da versão anterior]** Um cliente tem 1—n `ad_accounts` (contas Meta), e a maioria dos casos reais tem 1 propriedade GA4 por cliente (1 site principal). Mas o caso de um cliente com múltiplos mercados/marcas — cada `ad_account` apontando para um domínio e, portanto, uma propriedade GA4 diferente — é real o suficiente para não ser ignorado, e comum o suficiente para não justificar uma tabela de mapeamento `client_ga4_properties` (over-engineering para o volume do MVP).

**Modelo escolhido:** coluna adicional `ga4_property_id` também em `ad_accounts` (nullable), funcionando como **override por conta**:

```sql
-- já incluída na migration 001_init.sql revisada (03-schema-banco.md §3.2)
ALTER TABLE ad_accounts ADD COLUMN ga4_property_id VARCHAR(32) NULL;
```

**Regra de resolução (implementada em `queries.py`, usada por `get_ga4_report` e `reconcile.py`):**
```sql
SELECT COALESCE(ad_accounts.ga4_property_id, clients.ga4_property_id) AS property_id_resolvido
FROM ad_accounts JOIN clients ON clients.id = ad_accounts.client_id
WHERE ad_accounts.id = :ad_account_id;
```
- Caso comum (1 propriedade por cliente): `ad_accounts.ga4_property_id` fica `NULL` para todas as contas, e a resolução sempre cai no valor de `clients` — nenhum trabalho extra de cadastro no caso comum.
- Caso multi-propriedade: `scripts/seed.py` (contrato em `07-seguranca.md` §7.2b) permite informar `--ga4-property-id` por `ad_account_id` especificamente, sobrescrevendo o padrão do cliente só para aquela conta.
- Se `COALESCE` resultar em `NULL` (nem a conta nem o cliente têm propriedade cadastrada), `get_ga4_report`/`reconcile.py` retornam erro estruturado `{"ok": false, "error": {"code": "GA4_PROPERTY_NOT_CONFIGURED"}}` — nunca tentam adivinhar ou usar a propriedade de outro cliente.

## 5.2 Ferramenta MCP `get_ga4_report` (grupo GA4)

| Entrada | Tipo | Obrig. | Default |
|---|---|---|---|
| `property_id` | str | sim | — |
| `date_range` | {start, end} | não | últimos 30d |
| `dimensions` | list[str] | não | ["date","sessionCampaignName"] |
| `metrics` | list[str] | não | ["sessions","keyEvents","totalRevenue"] |
| `key_event_name` | str | não | evento principal do cliente (ex.: "purchase") |

**[FATO]** Método: `runReport` da GA4 Data API v1. Dimensões relevantes ao caso: `date`, `sessionSource`, `sessionMedium`, `sessionCampaignName`, `sessionManualAdContent`, `landingPagePlusQueryString`. Métricas: `sessions`, `keyEvents` (com filtro `eventName == key_event_name` quando aplicável — em GA4 atual, "conversões" são **key events**), `totalRevenue`. Persistência: `ga4_metrics_daily` (client_id, property_id, date, campaign_name, source, medium, sessions, key_events, revenue; UNIQUE por dimensões+date) — DDL completo em `03-schema-banco.md` §3.2b, migration `002_ga4.sql`. `property_id` é resolvido pela regra `COALESCE` de `ad_accounts`/`clients` (§5.1b) a partir do `ad_account_id`/`client_id` ativo da sessão — a ferramenta nunca recebe o property_id solto sem contexto de cliente/conta.

## 5.3 Cruzamento Meta × GA4 (`analysis/reconcile.py`)

**Chave de junção, em ordem de preferência:**
1. **UTM por campanha:** `sessionCampaignName` (GA4) × nome da campanha Meta — funciona quando `utm_campaign` usa o nome (ou id) da campanha. O check TRK-02 (doc 04) garante o pré-requisito; se o padrão do cliente usar `utm_campaign={{campaign.id}}` (parâmetro dinâmico da Meta), a junção é por id — mais robusta. **[RECOMENDAÇÃO]** padronizar novos anúncios com ids dinâmicos.
2. **Fonte agregada:** filtro `sessionSource IN (facebook, instagram, fb, ig, meta)` + `sessionMedium IN (cpc, paid, paid_social)` × total da conta Meta — fallback quando UTMs estão inconsistentes (o que, por si, já é diagnóstico TRK-02).
3. **Período:** sempre mesmo intervalo de datas, atenção a fuso: usar o fuso da propriedade GA4 e o `timezone_name` da conta Meta; se divergirem, comparar janelas ≥7d para diluir o efeito de borda (**[INFERÊNCIA]** dias isolados com fusos diferentes geram falso positivo).

**Saída da reconciliação (por campanha e total, período 30d):**
```json
{"campaign": "...", "conv_meta": 120, "conv_ga4": 95, "ratio": 1.26,
 "clicks_meta": 4300, "sessions_ga4": 3700, "click_session_ratio": 0.86,
 "flags": []}
```

## 5.4 Detecção de discrepâncias — interpretação

**[FATO — natureza dos dados]** Meta e GA4 *nunca* batem 1:1: atribuição (Meta: cliques+views na janela configurada; GA4: modelo próprio baseado em sessão), consentimento/bloqueadores, e modelagem. A faixa "normal" esperada é Meta acima do GA4.

| Sintoma | Faixa/Regra inicial | Hipóteses diagnósticas (ordem de verificação) |
|---|---|---|
| Meta ≫ GA4 (>+40%) | TRK-01 `alerta_acima` **[HIPÓTESE]** | dedup Pixel×CAPI falhando (event_id ausente) → ver EMQ/eventos na UI; janela de atribuição com peso de view; GA4 perdendo tag na página de conversão |
| Meta < GA4 | TRK-01 `alerta_abaixo` | Pixel/CAPI não disparando no evento; evento principal mal mapeado em `clients.primary_event`; bloqueio de domínio |
| clicks_meta ≫ sessions_ga4 (ratio < 0.7) **[HIPÓTESE]** | novo check TRK-04 candidato | UTM quebrada/redirect que perde parâmetros; página lenta (clique sem sessão); tag GA4 ausente na LP |
| Discrepância mudou de patamar de repente | Δratio > 0.2 entre semanas **[HIPÓTESE]** | algo quebrou em data específica → cruzar com deploys/mudanças (perguntar ao cliente) |

**Limite honesto (declarado no relatório):** por dados, o agente localiza *onde e desde quando* a medição diverge e *quais* hipóteses testar; a confirmação usa ferramentas de UI (Test Events, Tag Assistant, EMQ no Gerenciador de Eventos) executadas por humano — o agente entrega o roteiro de QA passo a passo (Nível 3/4-texto).
