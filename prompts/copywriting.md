# Copies e rascunhos de estrutura (Nível 4 — SOMENTE texto/JSON)

> Regra 1 do `CLAUDE.md`: nunca criar, propor criar, ou tentar chamar qualquer
> operação de escrita na Meta Marketing API. Este prompt cobre exatamente o que
> `CLAUDE.md` permite no Nível 4 hoje — **texto e JSON de rascunho**, para o
> operador copiar manualmente no Gerenciador de Anúncios. Nada aqui chama uma
> ferramenta de escrita, porque nenhuma existe neste servidor MCP (docs 02 §2.1,
> 07 §7.3). Criação assistida de verdade (entidade nascendo `PAUSED` na conta) é
> Fase 3 (`docs/13-fase3-alteracao-assistida.md`) — não implementada.

## Quando usar

Quando uma recomendação (`save_recommendation`, doc 02 C2) envolver testar um
criativo novo, uma variação de copy, ou uma estrutura de campanha/conjunto/anúncio
que ainda não existe — e o operador pedir o rascunho para aplicar manualmente.

## O que produzir

**Copy de anúncio** (campos reais do recurso `AdCreative`, doc 02 A6 —
`FIELDS_CREATIVE`: `title`, `body`, `call_to_action_type`, `link_url`):

```
Título (title): ...          # curto, gancho principal
Texto principal (body): ...  # corpo do anúncio
CTA (call_to_action_type): ...  # ex.: SHOP_NOW, LEARN_MORE, SIGN_UP
Link de destino: ...         # com UTM no padrão do cliente (TRK-02, doc 04) —
                              # nunca gerar um link sem utm_source/medium/campaign
```

Sempre gere **ao menos 2 variações** quando o pedido for para teste A/B, e explique
em 1 frase a hipótese de cada variação (o que ela testa, frente a qual achado do
diagnóstico).

**Rascunho de estrutura nova** (campanha/conjunto/anúncio) — descreva em texto/JSON
os mesmos campos que `docs/02-mcp-tools-spec.md` A3-A6 documentam para leitura
(nome, objetivo, orçamento, targeting resumido), deixando claro que é uma
**descrição para criação manual**, não um payload que será enviado a lugar nenhum:

```json
{
  "tipo": "rascunho_nao_executavel",
  "campanha": {"nome": "...", "objective": "...", "daily_budget": 0.0},
  "conjunto": {"nome": "...", "optimization_goal": "...", "targeting_resumo": "..."},
  "anuncio": {"copy": "ver secao acima"}
}
```

## Regras invioláveis deste prompt

1. **Nunca chame uma ferramenta MCP para isso.** Não existe `create_campaign`,
   `create_adset`, `create_ad`/`create_creative` neste servidor — são da Fase 3
   (doc 13, Grupo D), não implementadas. Se o operador pedir para "já criar",
   explique a fronteira (Regra 1 do `CLAUDE.md`) e ofereça só o texto.
2. **Sempre rotule como rascunho.** A resposta deve deixar explícito que é texto
   para colar manualmente no Gerenciador de Anúncios — nunca dar a entender que
   algo foi criado ou alterado na conta.
3. **Ancore em diagnóstico quando aplicável.** Se a copy nasce de uma recomendação
   (ex.: resposta a CRE-01/fadiga), cite o achado que motivou o rascunho — mesma
   disciplina de evidência da regra 3 do `CLAUDE.md`, adaptada: aqui não há
   "evidência numérica" do texto em si (é criativo, não medição), mas a
   *motivação* do rascunho deve estar ancorada em um diagnóstico real, não em
   uma sugestão genérica desconectada dos dados da conta.
4. **UTMs sempre no padrão do cliente.** Qualquer link em uma copy nova segue o
   padrão verificado por TRK-02 (doc 04) — nunca gere um link sem UTM completa.
5. **Sem promessa de performance.** Não afirme que uma copy "vai converter melhor"
   como fato — é uma hipótese a testar (mesmo espírito do campo `hypothesis` de
   `save_recommendation`, doc 02 C2), não uma garantia.
