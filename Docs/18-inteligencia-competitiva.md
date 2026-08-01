# 18 — Inteligência Competitiva via Ad Library (avaliação de capacidade nova)

> Documento novo (revisão de planejamento completo, 2026-07-31), originado da avaliação de um achado de pesquisa externa (Passo 3 da auditoria de prontidão). Diferente dos docs 12-15 (que evoluem o que o agente pode fazer **na própria conta do cliente**), esta capacidade é sobre ler dados **públicos, de terceiros** (concorrentes) — uma categoria de dado e de risco diferente, por isso um documento próprio em vez de uma seção do doc 13.

## 18.1 O que é, com precisão, e por que não é "mais uma ferramenta de leitura"

A **Ad Library** da Meta é um repositório público de anúncios ativos (e, para anúncios políticos/de temas sociais, também inativos recentes) que qualquer pessoa pode consultar — inclusive via API, sem precisar de acesso à conta do anunciante. Isso significa que o Sentinela poderia, em tese, mostrar ao operador quais anúncios um concorrente nomeado está veiculando agora, e há quanto tempo.

**[FATO — verificado por busca em 2026-07-31, fontes ao fim deste documento]** A limitação central, que muda o que essa capacidade consegue entregar: **anúncios comerciais (não políticos/não de temas sociais) não expõem gasto, impressões nem dados de segmentação** — nem pela API, nem pela interface web. Só se obtém **metadado estrutural** (id do anúncio, página anunciante, texto/criativo, link de snapshot da peça) e a **data de início de veiculação**. Faixas de gasto só existem para anúncios políticos/de temas sociais — que não é o caso típico dos clientes do Sentinela.

**Consequência direta:** esta capacidade não permite "benchmark de investimento do concorrente" (não existe esse dado para ads comerciais) — só permite **sinal de criativo e permanência** ("este concorrente está rodando este anúncio há X dias" como proxy indireto de "provavelmente está funcionando para ele, senão já teria trocado").

## 18.2 Classificação nos 6 níveis de atuação (doc 00 §0.2)

| Nível | Aplica-se? | Como |
|---|---|---|
| 1 — Leitura | **Sim** | Nova ferramenta de leitura (`get_competitor_ads`, §18.5) consulta a Ad Library por página anunciante (concorrente), sem tocar a conta do cliente |
| 2 — Diagnóstico | **Parcialmente** | Só no sentido fraco: "concorrente X mantém o mesmo criativo ativo há N dias" é um fato observável, não uma anomalia do cliente — não é diagnóstico no mesmo sentido do doc 04 (que sempre compara o cliente contra sua própria série histórica) |
| 3 — Recomendação | **Parcialmente, com evidência marcada como mais fraca** | "Considerar testar um ângulo criativo semelhante ao que o concorrente Y sustenta há X dias" é uma recomendação legítima, mas a evidência é presença/duração, não performance — precisa ser rotulada de forma que o operador nunca confunda com evidência de performance interna (§18.4) |
| 4 — Alteração assistida | Não se aplica | Não existe "escrita" possível numa página de concorrente — este nível é sobre a própria conta do cliente |
| 5 — Execução controlada | Não se aplica | Idem |
| 6 — Monitoramento contínuo | **Sim, reaproveitando a Fase 2** | Uma varredura periódica (semanal, não diária — Ad Library não muda hora a hora) dos concorrentes cadastrados de um cliente é um caso de uso natural para o mesmo runtime headless do doc 12, não uma infraestrutura de agendamento nova |

## 18.3 Dimensões de viabilidade (mesmo formato usado para as demais capacidades)

| Dimensão | Avaliação |
|---|---|
| **API/dependência** | Ad Library API (`ads_archive` no Graph API), endpoint distinto da Marketing API — não usa o token `ads_read` da conta do cliente; é uma concessão separada, no nível do app |
| **Permissão** | **[FATO — verificado por busca]** Exige App Review próprio para uso em volume — trilha de aprovação **separada** da já prevista para `ads_management` (doc 13 §13.3); prazo típico publicado pela Meta de 4-6 semanas, com relatos de 6-8 semanas para casos de uso de inteligência de anúncios especificamente |
| **Limitações** | Sem gasto/impressões/segmentação para anúncios comerciais (§18.1); rate limit compartilha o orçamento padrão do Graph API do app (≈200 chamadas/hora/token em nível de desenvolvimento — o mesmo tipo de limite já tratado no doc 02 §2.0, não um mecanismo novo); paginação consome bastante desse orçamento (uma varredura de 10.000 resultados a 25/página consome ≈400 chamadas) — inviabiliza varredura ampla e favorece lista curta e deliberada de concorrentes por cliente |
| **Review humano** | Toda recomendação baseada nesta fonte carrega rótulo explícito de origem (`evidence.source='ad_library'`, §18.4) — nunca se mistura, na apresentação ao operador, com evidência de performance medida (Meta Insights/GA4) |
| **Rollback** | Não aplicável — capacidade 100% de leitura, sem qualquer ação reversível ou irreversível envolvida; dimensão citada aqui só para manter o mesmo formato de avaliação das demais capacidades, não porque haja risco de execução |
| **Produção (o que de fato entraria em código)** | Ver §18.5 |

## 18.4 Evidência de origem competitiva — regra de rotulagem

**[RECOMENDAÇÃO]** Toda `evidence` (doc 02 C1) originada de dado de concorrente usa um `metric` prefixado (`competitor.dias_ativo`, `competitor.criativo_sustentado`) e um campo adicional `evidence.source='ad_library'` — isso não é cosmético: a regra 3 do `CLAUDE.md` (doc 01 §1.3) exige que todo diagnóstico cite evidência numérica, mas não distingue hoje entre "medido na própria conta" e "observado publicamente sobre terceiro". Sem essa distinção explícita, um relatório poderia, sem querer, dar ao dado de concorrente o mesmo peso epistêmico de um dado medido — o que seria enganoso, já que "concorrente ainda roda este anúncio" é uma inferência sobre a intenção dele, não uma medição de resultado.

## 18.5 O que entraria em produção, se e quando priorizado

**Não implementado agora** — a decisão desta auditoria é registrar a avaliação e a classificação, não construir. Se priorizado no futuro:

1. **Tabela nova** `competitor_pages (id, client_id, page_id, label, added_at)` — lista curta e deliberada de concorrentes por cliente, cadastrada via `scripts/seed.py` (extensão do contrato do doc 07 §7.2b) ou uma ferramenta MCP dedicada de cadastro.
2. **Ferramenta de leitura nova (Grupo F)** `get_competitor_ads(client_id, page_id, active_only=true)` — Ad Library API, mesmo padrão de envelope de retorno do doc 02 §2.0, mesmo tratamento de rate limit (§18.3).
3. **Tabela de snapshot** `competitor_ad_snapshots (id, client_id, page_id, ad_archive_id, first_seen_at, last_seen_at, snapshot_url)` — permite calcular `dias_ativo` sem re-consultar a Ad Library toda vez (varredura semanal só atualiza `last_seen_at`).
4. **Candidato de checklist (v2, não v1.1 — depende deste módulo existir primeiro, mesmo critério do doc 04 §4.5):** `check_id COMP-01`, severidade `info`, rule "concorrente cadastrado sustenta o mesmo criativo por >`N` dias `[HIPÓTESE]`" — só dispara diagnóstico informativo, nunca crítico/atenção (a natureza do dado é fraca demais para justificar urgência).
5. **Reaproveita o runtime da Fase 2 (doc 12 §12.0):** varredura semanal via o mesmo mecanismo `claude -p` headless local, sem infraestrutura de agendamento nova.

## 18.6 Posicionamento no roadmap

Esta capacidade **não depende de nenhuma fase de escrita** (Fases 3-5) nem do App Review de `ads_management` — depende só do seu próprio App Review de Ad Library API. Poderia, em tese, ser priorizada em paralelo com a Fase 2 (doc 12) ou até antes, mas **não há demanda nomeada de nenhum cliente hoje** — por isso entra no mesmo critério de priorização do doc 16 (extensibilidade): avaliar e documentar agora, construir só quando houver necessidade concreta.

## 18.7 Fontes

[Meta Ad Library Limitations for Performance Marketers 2026](https://adlibrary.com/posts/why-meta-ad-library-isnt-enough-for-performance-marketers-2026) · [Meta Ad Library API Limitations: 7 Walls Developers Hit in 2026](https://adlibrary.com/posts/meta-ad-library-api-limitations) · [Meta Ad Library Free API 2026: Quota, Fields, Limits & When to Upgrade](https://adlibrary.com/posts/meta-ad-library-free-api-2026) · [Meta Ads Library API 2026: Graph API, Impressions & Spend](https://www.admapix.com/blog/ad-intelligence/meta-ads-library-api-developers)
