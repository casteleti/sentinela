# Sentinela — Agente de Auditoria Meta Ads

Agente de auditoria, diagnóstico e recomendação para contas Meta Ads (com
integração complementar de leitura ao GA4), operado via Claude Code + servidor
MCP próprio + PostgreSQL local. Especificação completa em `Docs/00-visao-geral.md`.

**Status deste ambiente (atualizado 2026-08-01):** ponta a ponta funcionando —
Postgres rodando, banco e roles criados, migrations aplicadas, código
implementado e testado (`pytest` 113/113), **e credenciais reais já validadas**
(token Meta `ads_read` + service account GA4, ver `scripts/smoke_readonly.py`).
Já existe coleta real (`snapshot_account`) rodada contra uma conta de anúncios
real (Brazilleads).

## 1. Pré-requisitos já resolvidos neste ambiente

- Python 3.13 (Laragon) + venv em `.venv/` com todas as dependências instaladas.
- PostgreSQL 18 (Laragon) rodando em `127.0.0.1:5432`.
- Banco `sentinela` criado, isolado do cluster (que também tem outros bancos
  de outros projetos — não tocados).
- Roles `sentinela_mcp` (RLS) e `sentinela_dashboard` (`BYPASSRLS`, só `SELECT`)
  criados com os grants exatos de `Docs/03-schema-banco.md` §3.3.
- Migrations `001_init.sql` e `002_ga4.sql` aplicadas — RLS habilitado e
  validado nas tabelas de dado de cliente.
- Um cliente de demonstração (`acme`, dados sintéticos) e um cliente real
  (`brazilleads`, conta `act_1384106136900043`) cadastrados — visíveis no
  dashboard.
- `META_SYSTEM_USER_TOKEN` e `GOOGLE_APPLICATION_CREDENTIALS` já configurados
  e validados nesta máquina (seção 3 abaixo é o passo a passo para replicar
  em outro ambiente, não uma pendência aqui).

## 2. Setup do zero (se precisar recriar em outra máquina)

### 2.1 Python

```bash
"C:\laragon\bin\python\python-3.13\python.exe" -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

### 2.2 PostgreSQL (Laragon)

Suba o serviço (se não estiver rodando):

```bash
"C:\laragon\bin\pgsql\bin\pg_ctl.exe" -D "C:\laragon\bin\pgsql\data" -l "C:\laragon\bin\pgsql\data\logfile.log" start
```

Crie o banco e os roles (senhas de exemplo — troque pelas suas e reflita em `.env`):

```bash
psql -U postgres -h 127.0.0.1 -p 5432 -d postgres -c "CREATE DATABASE sentinela;"
psql -U postgres -h 127.0.0.1 -p 5432 -d sentinela -c "CREATE ROLE sentinela_mcp LOGIN PASSWORD '<senha-mcp>';"
psql -U postgres -h 127.0.0.1 -p 5432 -d sentinela -c "CREATE ROLE sentinela_dashboard LOGIN PASSWORD '<senha-dash>' BYPASSRLS;"
```

### 2.3 `.env`

```bash
cp .env.example .env
```

Preencha `DATABASE_URL_MCP`/`DATABASE_URL_DASHBOARD`/`DATABASE_URL_MIGRATE` com
as senhas escolhidas acima (localmente, `pg_hba.conf` está em modo `trust`, então
a senha na DSN não é checada — mas já deixe preenchida para quando migrar a
Supabase, `Docs/03-schema-banco.md` §3.4).

### 2.4 Migrations

```bash
.venv\Scripts\python.exe scripts\migrate.py
```

### 2.2b Recuperação — se o cluster Postgres for reinicializado do zero

Já aconteceu nesta máquina (Laragon reextraiu os binários do Postgres e o
cluster voltou vazio, com `pg_hba.conf` revertido para `md5`). Sintoma:
`FATAL: password authentication failed` ou `FATAL: role "sentinela_mcp" does
not exist`. Recuperação (nenhum dado de outro projeto no cluster é tocado):

1. Confira `pg_hba.conf` (`C:\laragon\data\pgsql\pg_hba.conf` ou equivalente) —
   se estiver em `md5` nas linhas `local`/`127.0.0.1/32`/`::1/128`, troque para
   `trust` (decisão documentada, doc 07 §7.4) e recarregue:
   ```bash
   "C:\laragon\bin\pgsql\bin\pg_ctl.exe" reload -D "C:\laragon\data\pgsql"
   ```
2. Confirme se o banco `sentinela` e os roles ainda existem:
   ```bash
   psql -U postgres -h 127.0.0.1 -p 5432 -d postgres -c "\l"
   ```
3. Se não existirem, recrie (senhas devem bater com as já salvas no `.env`,
   não invente novas — ver §2.3):
   ```bash
   psql -U postgres -h 127.0.0.1 -p 5432 -d postgres -c "CREATE DATABASE sentinela;"
   psql -U postgres -h 127.0.0.1 -p 5432 -d sentinela -c "CREATE ROLE sentinela_mcp LOGIN PASSWORD '<mesma senha do .env>';"
   psql -U postgres -h 127.0.0.1 -p 5432 -d sentinela -c "CREATE ROLE sentinela_dashboard LOGIN PASSWORD '<mesma senha do .env>' BYPASSRLS;"
   ```
4. Rode `scripts\migrate.py` (§2.4) de novo — é seguro, ele só aplica versões
   ainda não registradas em `schema_migrations`.
5. Recadastre os clientes com `scripts\seed.py` (dado de cliente não sobrevive
   a uma reinicialização do cluster; a única forma de não perder isso de novo
   é um backup real do Postgres, fora do escopo do MVP — doc 16 §16.3 já lista
   backup como pendência do degrau de escala, não do ambiente de 1 cliente).

### 2.5 Cadastro do primeiro cliente

```bash
.venv\Scripts\python.exe scripts\seed.py --client-slug meu-cliente --name "Nome do Cliente" \
    --primary-event purchase --ad-account act_XXXXXXXXX
```

## 3. Pendências humanas (só você pode resolver)

> Nesta máquina, os itens 1-2 já estão feitos e validados (§1 acima). Esta
> seção é o passo a passo para replicar em outra máquina/ambiente novo.

1. **App Meta + System User + token `ads_read`** (`Docs/07-seguranca.md` §7.2):
   1. Crie um app em developers.facebook.com (tipo Business), associado ao seu
      Business Manager. Modo de desenvolvimento é suficiente para uso interno.
   2. No Business Manager, crie um System User, atribua as contas de anúncio
      (acesso de análise/leitura) e gere um token com **somente `ads_read`**
      (nunca `ads_management` — o servidor recusa iniciar se detectar essa
      permissão, guard-rail G2).
   3. Cole o token em `META_SYSTEM_USER_TOKEN` no `.env`.
2. **Projeto GCP + service account GA4** (`Docs/05-integracao-ga4.md` §5.1):
   1. Crie um projeto no Google Cloud, habilite a Google Analytics Data API.
   2. Crie uma service account, baixe a chave JSON em `secrets/ga4-service-account.json`
      (pasta já no `.gitignore`).
   3. Adicione o e-mail da service account como Leitor (Viewer) na propriedade
      GA4 de cada cliente.
   4. `GOOGLE_APPLICATION_CREDENTIALS` no `.env` já aponta para esse caminho.
3. **Reconfirmar `META_API_VERSION`** no changelog oficial da Meta
   (`developers.facebook.com/docs/graph-api/changelog`) — fixada em `v25.0`
   nesta implementação (verificada em 2026-07-31), mas a Meta lança novas
   versões ~3x/ano (`Docs/02-mcp-tools-spec.md` §2.0).
4. Sem os itens 1–2, as ferramentas de leitura da Meta/GA4 retornam erro
   estruturado (`{"ok": false, "error": {...}}`) — o resto do sistema (banco,
   registro de diagnósticos/recomendações/decisões, dashboard) já funciona
   sem eles, como demonstrado pelos clientes de teste já cadastrados.

## 4. Como colocar tudo no ar

### 4.1 Dashboard (somente leitura)

```bash
.venv\Scripts\python.exe -m dashboard.app
```

Abre em `http://127.0.0.1:8000` (host/porta configuráveis via `DASHBOARD_HOST`/`DASHBOARD_PORT`
no `.env`). Rode a partir da raiz do repositório — o pacote foi instalado em
modo editável (`pip install -e .`), então `dashboard`, `db`, `meta` etc. já são
importáveis diretamente, sem precisar mudar de diretório.

### 4.2 Servidor MCP (para o Claude Code conversar com o Sentinela)

Adicione ao seu `claude_desktop_config.json` (ou equivalente do Claude Code):

```json
{
  "mcpServers": {
    "sentinela": {
      "command": "C:\\laragon\\www\\sentinela\\.venv\\Scripts\\python.exe",
      "args": ["-m", "mcp_server.server"],
      "cwd": "C:\\laragon\\www\\sentinela"
    }
  }
}
```

O servidor roda via stdio, iniciado pelo próprio Claude Code — não precisa
subir manualmente. Para testar isoladamente fora do Claude Code:

```bash
.venv\Scripts\python.exe -m mcp_server.server
```

(fica esperando entrada JSON-RPC via stdin — `Ctrl+C` para sair).

### 4.3 Testes

```bash
.venv\Scripts\python.exe -m pytest tests/ -v
```

### 4.4 Smoke test de guard-rails (rodável a qualquer momento)

```bash
.venv\Scripts\python.exe scripts\smoke_readonly.py
```

### 4.5 Backup do banco (Docs/19 §5.0 — prioridade crítica)

O cluster Postgres local já caiu 2× numa mesma sessão de desenvolvimento (uma delas
apagando banco e roles por completo — ver `Docs/19-estado-atual-e-proximos-passos.md`
§6.4). Rode isto periodicamente (o mais simples: uma tarefa diária no Windows Task
Scheduler apontando para o comando abaixo):

```bash
.venv\Scripts\python.exe scripts\backup_db.py
```

Grava um dump comprimido (`pg_dump -Fc`) em `backups/` (gitignorado — tem dado real
de cliente, nunca deveria ir para o Git), mantendo os 14 mais recentes automaticamente.
Restaurar (testado manualmente em 2026-08-01, restauração completa confirmada):

```bash
.venv\Scripts\python.exe scripts\backup_db.py --restore sentinela_20260802_212506.dump
```

`backups/` nunca é commitado — é puramente local, assim como `secrets/`.

## 5. Estrutura do repositório

Ver `Docs/01-arquitetura.md` §1.2 para a especificação completa. Resumo:

```
src/
├── mcp_server/   servidor MCP (ferramentas de leitura Meta/GA4 + registro no banco)
├── meta/         cliente HTTP GET-only (guard-rail G1), endpoints, normalização
├── ga4/          cliente GA4 Data API
├── db/           conexão Postgres, migrations, queries nomeadas
├── analysis/     anomalias (checklist) e reconciliação Meta×GA4
└── dashboard/    FastAPI + HTMX, somente leitura
checklists/       checklist de auditoria versionado (YAML)
scripts/          migrate.py, seed.py, smoke_readonly.py
tests/            unit/ e integration/ (isolamento RLS)
Docs/             especificação completa (00 a 18)
```
