# checklists/skills/ — base de conhecimento de mídia paga

## O que é isto e o que NÃO é

Isto é uma **base de referência qualitativa** para o agente consultar durante
uma auditoria, cobrindo domínios de mídia paga que `checklists/auditoria_v1.yaml`
não cobre hoje (funil, landing page/CRO, oferta, segmentação, especificidades
de plataforma). **Não é**, por si só, um checklist mecânico: nada aqui roda
automaticamente via `src/analysis/anomalies.py::CHECK_HANDLERS` a menos que
esteja explicitamente marcado `status_integracao: mecanico` E tenha sido
registrado como `check_id` novo em `auditoria_v1.yaml` (isso ainda não foi
feito para nenhuma regra destes arquivos — é um passo futuro, deliberado,
não automático).

Se este arquivo divergir do código, o código vence — mesma hierarquia de
confiança do [Docs/19](../../Docs/19-estado-atual-e-proximos-passos.md) §7.

## Origem

Gerado a partir do kit em `Docs/skills/` (`PROMPT_GENERATOR_SKILLS_SUITE.md` +
`EXEMPLOS_SKILLS_YAML.md`), com três correções deliberadas em relação ao kit
original:

1. **Caminho e naming corrigidos** para este repositório (o kit apontava para
   `/mnt/user-data/outputs/checklists/`, sandbox do claude.ai, e usava prefixo
   numérico `NN_` que colide com a convenção real de `auditoria_v1.yaml`).
2. **Campo `confianca` (0.0–1.0) com "justificativa" removido.** O kit pedia
   para o modelo inventar números como `confiança: 0.92` com
   `justificativa: "testado em 30+ campanhas, 87% sucesso"` — isso é prosa
   plausível, não evidência real, e contradiz a regra 3 do `CLAUDE.md` (toda
   afirmação de diagnóstico cita evidência numérica real, nunca de memória) e
   a regra 4 (aprendizado não confirmado nunca vira fato). No lugar, cada
   regra usa `epistemic_status`, o mesmo vocabulário da tabela `learnings`
   (`Docs/03-schema-banco.md` §3.2): todo item nasce `hipotese` e só sobe de
   status com evidência real deste projeto, registrada via `save_learning()`
   depois de um ciclo de execução/remedição real — não por geração de texto.
3. **Campo `status_integracao` novo**, ausente no kit, para não confundir
   "regra bem escrita" com "regra que o sistema consegue checar sozinho":
   - `mecanico` — o dado já é coletado hoje (Meta Insights API via
     `src/meta/client.py`, ou GA4 via `src/ga4/client.py`, já persistido em
     `metrics_daily`/`entity_snapshots`). Pode virar `check_id` real em
     `auditoria_v1.yaml` com handler em `anomalies.py` — trabalho futuro, não
     feito aqui.
   - `processual` — nenhum coletor existe para este dado (ex.: velocidade de
     LP, status de tag GTM). Só vira diagnóstico se o operador informar o dado
     ou o agente perguntar explicitamente — igual ao tratamento hoje dado a
     SYN-01/02 em `auditoria_v1.yaml`.
   - `especulativo` — o domínio inteiro depende de uma integração que não
     existe no roadmap confirmado (ex.: Google Ads — só cogitado em
     `Docs/16-extensibilidade.md`, sem cliente real usando).

## Como usar durante uma auditoria

1. `checklists/auditoria_v1.yaml` continua sendo a fonte de checks mecânicos
   reais — rodar primeiro, seção `tracking` antes das demais (mesma regra do
   `CLAUDE.md`).
2. Estes arquivos são para **aprofundar** um achado depois que um check
   mecânico (ou uma pergunta do operador) aponta para aquele domínio — ex.:
   `TRK-01` disparou → consultar `tracking_mensuracao_v1.yaml` para hipóteses
   de causa raiz mais específicas antes de escrever o diagnóstico.
3. Toda regra `processual` ou `especulativo` usada numa auditoria real deve
   ser citada como tal no diagnóstico — nunca apresentar um limiar
   `[HIPÓTESE]` de mercado geral como se fosse medição da conta do cliente.
4. Regras aqui **nunca substituem** a exigência do `CLAUDE.md` regra 3: toda
   afirmação de diagnóstico cita evidência numérica real vinda de ferramenta
   MCP ou do banco. Estes arquivos fornecem hipóteses de causa raiz e
   recomendações candidatas — não evidência.

## Arquivos

| Arquivo | Domínio | status_integracao |
|---|---|---|
| `funil_diagnostico_v1.yaml` | Estágio do funil com maior drop-off | mecanico |
| `landing_page_cro_v1.yaml` | Fricção de LP + tagueamento por componente | misto |
| `tracking_mensuracao_v1.yaml` | Aprofundamento de TRK-01/02/03 | misto |
| `criativos_copy_v1.yaml` | Ângulo/fadiga de copy + geração assistida (matriz) | misto |
| `portfolio_criativos_v1.yaml` | Distribuição bandit + fila de rotação de criativos | misto |
| `oferta_proposta_valor_v1.yaml` | Força da oferta/proposta de valor | processual |
| `segmentacao_publicos_v1.yaml` | Qualidade de targeting/lookalike | misto |
| `meta_ads_specifics_v1.yaml` | Relevance score, placement, CBO/ABO | mecanico |
| `google_ads_specifics_v1.yaml` | Quality Score, impression share | especulativo (sem integração) |
| `ga4_gtm_setup_v1.yaml` | Estrutura de eventos GA4/GTM | misto |
| `VALIDATION_RULES.yaml` | Padrão estrutural que estes arquivos seguem | — |

## Evolução

Mesmo mecanismo do checklist principal: se o agente notar algo não coberto,
registra como `ADHOC-<DOMINIO>-<n>` no campo `evoluiu_por` da regra mais
próxima e propõe a mudança ao operador antes de editar o YAML (`Docs/04`
§4.4.4).
