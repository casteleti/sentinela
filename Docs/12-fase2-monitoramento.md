# 12 — Fase 2: Monitoramento Contínuo (Nível 6 antecipado sobre dados de leitura)

> Documento novo (revisão de planejamento completo, 2026-07-31). Ainda **somente leitura** na Meta — mesmos guard-rails G1-G5 do doc 07. O que muda é o **padrão de execução**: sai do "sob demanda, dentro de uma sessão de chat" e entra "agendado, sem humano na hora". Pré-requisito: MVP aprovado no gate da Semana 5-6 (doc 08).
> **Consolidação (auditoria de prontidão, 2026-07-31):** o runtime de execução foi revisado (§12.0, mini-ADR) — em vez de um script Python chamando a Claude API diretamente e reimplementando validação, a Fase 2 roda o próprio **Claude Code em modo headless local**, reaproveitando os servidores MCP e a validação já existentes. §§12.1-12.3 reescritos para refletir isso; §§12.4-12.8 mudam só em referências pontuais.
> **Mudança de motor (2026-07-31):** `alerts` (§12.4) convertida para PostgreSQL, com RLS habilitado desde a migration (mesmo padrão do doc 03 §3.3).

## 12.0 Mini-ADR — Runtime: Claude Code headless local, não script cru nem hospedado

**Contexto [FATO — verificado por busca em 2026-07-31]:** o Claude Code CLI tem um modo não-interativo (`claude -p "<prompt>"`, "headless"/"print mode") que processa um prompt e encerra, sem UI de sessão — desenhado exatamente para automação via `cron`/agendador de tarefas, com flags para restringir as ferramentas disponíveis (`--allowedTools`) e para escolher o modelo. Pesquisa externa sugeriu esse modo, rodando em VPS/GitHub Actions, como runtime operacional alternativo a um app próprio.

**Alternativas consideradas:**
1. Manter o desenho original: `scripts/monitor_daily.py` em Python puro, chamando a Claude API (Messages API) diretamente e reimplementando a validação de schema (pydantic) e a lógica de dois estágios fora do servidor MCP.
2. Claude Code headless (`claude -p`) rodando **localmente** (Windows Task Scheduler, mesma máquina do operador), conectado aos mesmos servidores MCP e usando os mesmos prompts/CLAUDE.md já validados na sessão interativa.
3. Claude Code headless rodando **hospedado** (VPS, GitHub Actions, ou o recurso de agentes agendados na nuvem) — a forma como a pesquisa externa descreveu a alternativa.

**Decisão: (2).**

**Justificativa:**
- Elimina a duplicação de caminho de validação que o desenho original (alternativa 1) precisava resolver explicitamente à força ("chama as mesmas funções internas para não haver dois caminhos de validação divergentes") — em modo headless, é **literalmente a mesma sessão de ferramentas MCP** da Fase 1, só disparada sem humano na hora. `save_diagnosis`/`save_recommendation` são chamados exatamente como na sessão interativa, com a mesma validação pydantic (doc 02, C1/C2), sem reimplementar nada em paralelo.
- Continua **100% local**: o agendador do Windows dispara `claude -p` na própria máquina do operador — não contraria a premissa "nada roda hospedado no MVP" (doc 01 §1.4), porque essa premissa vale até o gatilho de escala do doc 16 (degrau de 100 clientes), ainda não atingido.
- A alternativa 3 (hospedado) é rejeitada **agora** justamente por violar essa premissa — hospedar é um passo de infraestrutura que o doc 16 §16.3 já reconhece como necessário só no degrau de escala, não antes. O recurso de "agentes agendados na nuvem" também rodaria fora da máquina do operador e não teria acesso direto ao Postgres local (`127.0.0.1`) sem expor a rede — outro motivo para não adotar agora.
- Auditabilidade sai de graça: como é a mesma sessão de ferramentas, `tool_logs` (doc 03) já captura as chamadas automáticas sem nenhuma plumbing extra — o `session_id` só precisa de um prefixo identificável (`monitor_<data>`) para diferenciar de sessões de chat interativas.

**Consequências:** `scripts/monitor_daily.py` deixa de ser um script que fala com a Messages API; vira um script fino que invoca `claude -p` duas vezes por cliente (uma para triagem, outra para diagnóstico só do que escalar — §12.3), com prompts próprios (`prompts/monitor_triagem.md`, `prompts/monitor_diagnostico.md`), análogos a `prompts/auditoria.md`. **[HIPÓTESE — confirmar sintaxe exata em `claude --help` no momento da implementação]** a seleção de modelo (Haiku vs. Sonnet) e a restrição de ferramentas por invocação usam flags do CLI (`--model`, `--allowedTools`) cujo nome/sintaxe exata deve ser reconfirmada na versão do Claude Code vigente quando a Fase 2 for implementada — CLIs evoluem, e este documento não trava numa sintaxe que pode já ter mudado.

**Condição de reversão:** se `claude -p` não sustentar bem execução 100% não-interativa e desatendida (ex.: travar esperando confirmação em algum caso de borda não coberto por `--allowedTools`), cair de volta para a alternativa 1 — script chamando a Messages API direto —, mantendo o cuidado de reusar as mesmas funções internas de validação usadas pelas ferramentas MCP, para não duplicar a lógica.

## 12.1 O que muda em relação ao MVP

No MVP, todo diagnóstico nasce de uma sessão interativa: o operador pede a auditoria, o Claude Code raciocina e chama `save_diagnosis`/`save_recommendation` **enquanto conversa com o operador**. Na Fase 2, isso passa a rodar **sozinho, de madrugada, todo dia**, sem ninguém olhando na hora — o valor é detectar problema no dia em que ele aparece, não esperar a próxima vez que o operador abrir o chat.

Isso muda o "ator" que produz diagnóstico automático: não é mais uma sessão de chat aberta pelo operador, é o **mesmo Claude Code, em modo headless** (§12.0), disparado por agendador local, apontando para os mesmos servidores MCP do MVP. Não existe um segundo caminho de escrita no banco — é a mesma ferramenta `save_diagnosis`/`save_recommendation`, com a mesma validação, só que chamada por uma sessão não-interativa em vez de uma conversa.

## 12.2 Arquitetura do fluxo diário

```
Agendador (Windows Task Scheduler, local — cron não existe nativo no Windows)
   │  dispara 1×/dia, fora do horário de uso, por cliente ativo
   ▼
scripts/monitor_daily.py  (script fino: monta prompts, invoca o CLI, não fala com nenhuma API sozinho)
   │
   ├─ 1. claude -p "execute snapshot_account + rode o checklist (doc 04) para <cliente>"
   │      ──► mesma coleta e mesmas flags mecânicas do MVP (doc 02 B2, doc 04) — SEM LLM
   │          na etapa mecânica; é código determinístico, já existente no MVP, chamado
   │          via MCP tool como sempre
   │
   ├─ 2. Para cada flag mecânica disparada:
   │      2a. TRIAGEM: claude -p --model haiku "<prompt de triagem>" ──► decide "escalar"
   │          ou "descartar", schema pydantic próprio (TriageResult, §12.3)
   │      2b. Se escalar: DIAGNÓSTICO: claude -p --model sonnet "<prompt de diagnóstico>"
   │          ──► chama save_diagnosis/save_recommendation (MESMAS ferramentas MCP do MVP,
   │          mesma validação pydantic — doc 02 C1/C2), com source='automatico' (12.4)
   │
   └─ 3. Grava em alerts (tabela nova, 12.4) uma linha por diagnóstico crítico/atenção
          gerado — é isso que o dashboard (doc 11) e/ou o canal externo (12.5) mostram
```

## 12.3 Modelo de dois estágios — por que Haiku + Sonnet e não só um

**Motivação de custo, não de qualidade:** a maioria das flags mecânicas do checklist (doc 04) é ruído esperado ou já conhecido (ex.: uma campanha nova ainda em aprendizagem, uma variação normal de fim de semana). Rodar o modelo mais caro (Sonnet) para cada flag, todo dia, para todos os clientes, escalaria mal — ver 12.6. A triagem em dois estágios existe para gastar o modelo caro só onde ele agrega.

**Estágio 1 — Triagem (Haiku):**
- Entrada: a flag mecânica (`check_id`, métrica, valor, baseline, delta) + `clients.notes` (briefing) + `learnings` relevantes (mesmo `check_id`/cliente).
- Tarefa: classificar em `escalar` | `descartar_conhecido` | `descartar_ruido`, com 1 frase de justificativa.
- **[HIPÓTESE — validar na prática]** critério inicial de escalar: severidade mecânica `critico` sempre escala; `atencao` escala se não houver `learning` do mesmo `check_id`+cliente com `epistemic_status` explicando o padrão como já conhecido; `info` nunca escala automaticamente (só entra no próximo relatório interativo).
- Saída: JSON estruturado, schema pydantic próprio (`TriageResult`), validado antes de decidir o próximo passo — mesmo princípio da regra 3 do `CLAUDE.md` (nunca confiar em texto livre do modelo sem schema).

**Estágio 2 — Diagnóstico (Sonnet):**
- Só roda para flags marcadas `escalar`.
- Entrada: tudo que uma sessão interativa teria — evidência completa, histórico (`query_history`), briefing, aprendizados.
- Tarefa: produzir `finding` + `evidence` (mesmo contrato de `save_diagnosis`, doc 02 C1) e, se aplicável, um `recommendation` draft (mesmo contrato de C2, com `priority_score` **calculado pelo script**, nunca pelo modelo — igual à regra já valendo no MVP).
- Saída grava com `status='proposta'` — **não é aprovada automaticamente**; fica esperando o operador decidir, no chat, na próxima sessão (mesma etapa 10-11 do doc 06, só que agora a recomendação pode já existir antes do operador abrir a sessão).

## 12.4 Persistência — mudanças de schema (migration `003_fase2.sql`, aditiva, PostgreSQL)

```sql
ALTER TABLE diagnoses       ADD COLUMN source TEXT NOT NULL DEFAULT 'interativo' CHECK (source IN ('interativo','automatico'));
ALTER TABLE recommendations ADD COLUMN source TEXT NOT NULL DEFAULT 'interativo' CHECK (source IN ('interativo','automatico'));

CREATE TABLE alerts (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL REFERENCES clients(id),
  diagnosis_id BIGINT REFERENCES diagnoses(id),
  recommendation_id BIGINT REFERENCES recommendations(id),
  severity TEXT NOT NULL CHECK (severity IN ('atencao','critico')),
  message VARCHAR(500) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT now(),
  acknowledged_at TIMESTAMP          -- preenchido quando o operador vê no dashboard/chat
);
CREATE INDEX ix_alerts_unack ON alerts (acknowledged_at, severity);

ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
CREATE POLICY client_isolation ON alerts
  USING (client_id = current_setting('app.client_id', true)::bigint);
GRANT SELECT, INSERT, UPDATE ON alerts TO sentinela_mcp;  -- mesmo padrão de roles do doc 03 §3.3

INSERT INTO schema_migrations (version) VALUES (3);
```

Cada invocação `claude -p` de triagem/diagnóstico já grava em `tool_logs` como qualquer sessão do MVP (§12.0) — só o `session_id` ganha o prefixo `monitor_<data>` para diferenciar de sessões de chat interativas, mesma tabela, mesmo princípio de auditabilidade total (G5, doc 07).

## 12.5 Canal de alertas

**Canal primário (sempre existe, sem dependência nova): o dashboard (doc 11).** A rota `/` já mostra "decisões pendentes"; passa a mostrar também `alerts` não reconhecidos, ordenados por severidade. Isso não exige nenhuma integração externa — o operador abre o dashboard e vê o que apareceu de madrugada.

**Canal secundário (opcional, decisão do operador, não implementado por padrão):**
- **[IMPORTANTE]** O Laragon inclui **Mailpit**, mas Mailpit é um capturador de e-mail para **desenvolvimento/teste** — ele intercepta e-mails localmente, não entrega a uma caixa de entrada real. Não serve como canal de notificação para alertar o operador quando ele não está na máquina.
- Se houver necessidade real de ser avisado remotamente (celular, fora da máquina), as opções ficam **em aberto para decisão futura**, não implementadas nesta fase: SMTP real (Gmail/Outlook com senha de app), webhook para Telegram/Slack, ou serviço tipo Pushover. **[HIPÓTESE — decisão do operador]** cada uma tem custo/complexidade diferente; nenhuma foi escolhida porque a necessidade de notificação remota não foi confirmada — se o dashboard local já for suficiente (operador confere 1×/dia), não vale adicionar essa peça.

## 12.6 Estimativa de custo de tokens

**[HIPÓTESE — validar na prática; metodologia, não preço fechado]** Preço de API muda ao longo do tempo — não fixar número aqui como fato; a estimativa serve para dimensionar antes de comprometer orçamento, e deve ser recalculada com a tabela de preços vigente (`anthropic.com/pricing`) no início da Fase 2.

Metodologia de estimativa:
1. **Volume de flags/dia** ≈ (nº de clientes) × (nº médio de checks do YAML que geram flag/dia). Para 1 cliente com conta de porte médio, uma estimativa de partida é 0-5 flags/dia na maior parte dos dias (a maioria dos checks não dispara todo dia).
2. **Estágio 1 (Haiku), por flag:** prompt pequeno (flag + briefing curto + aprendizados relevantes) — ordem de grandeza de ~500-1.500 tokens de entrada, ~100-300 de saída (JSON estruturado curto). Roda para **100% das flags**.
3. **Estágio 2 (Sonnet), só para flags escaladas:** prompt maior (evidência completa + histórico + briefing) — ordem de grandeza de ~2.000-5.000 tokens de entrada, ~500-1.500 de saída (finding + evidence + recommendation). Roda só para a fração escalada (estimativa de partida: 20-40% das flags, dado o critério do §12.3).
4. **Custo mensal ≈** `clientes × dias_úteis_mês × flags/dia × (custo_haiku_por_chamada + fração_escalada × custo_sonnet_por_chamada)`.
5. **[RECOMENDAÇÃO]** antes de ativar a Fase 2 para todos os clientes, rodar 1 semana em **modo dry-run** (grava em `alerts` uma estimativa de tokens por chamada real, sem necessariamente rodar para todos os clientes) para calibrar os números acima com dados reais em vez de estimativa — o próprio `tool_logs`/log da Claude API já registra tokens por chamada, então essa calibração é gratuita, só requer olhar o dado depois de rodar.

## 12.7 Critério de precisão do alerta

**[HIPÓTESE — validar na prática]** Mesma lógica de validação cega do MVP (doc 08, Semana 5), adaptada para alertas automáticos:
- Toda semana das primeiras 4 semanas de Fase 2, o operador classifica manualmente uma amostra dos alertas gerados (todos, se o volume for baixo; amostra aleatória de ~20% se for alto) como `correto-relevante | correto-irrelevante | falso-positivo`.
- **Meta de aceite para sair do modo "monitorado de perto":** ≥80% `correto-relevante` (mesmo piso do MVP) e **zero** falso-positivo classificado como `critico` sem revisão (um falso alarme crítico recorrente destrói a confiança no canal mais rápido que qualquer outro erro).
- Se a meta não for atingida em 4 semanas, o ajuste é no critério de escalonamento do Estágio 1 (12.3), não no modelo — subir a régua de "quando escalar" antes de trocar de modelo.

## 12.8 Pré-requisitos e critério de avanço para a Fase 3

- MVP com gate da Semana 5-6 aprovado (doc 08) e rodando establemente há pelo menos 2-4 semanas adicionais em produção real (não só nas 3 contas de validação).
- Fase 2 rodando com a precisão do §12.7 atingida por pelo menos 2 semanas consecutivas.
- Nenhuma alteração de guard-rail de escrita nesta fase — a Fase 2 continua 100% leitura; ela só muda **quando** o diagnóstico acontece, não **o que** o sistema tem permissão de fazer na Meta.
