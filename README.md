<p align="center">
  <img src="docs/assets/banner.svg" alt="NLQuery: ask your database in plain English and get SQL you can trust" width="100%">
</p>

<p align="center">
  <b>Plain-English questions in, read-only MySQL out. Every query is checked by deterministic guardrails, runs on a read-only account and gets a confidence score before you see a single row.</b>
</p>

<p align="center">
  <a href="https://github.com/anascherif/NlQuery/actions/workflows/ci.yml"><img src="https://github.com/anascherif/NlQuery/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" alt="Python 3.11">
  <img src="https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white" alt="Next.js 16">
  <img src="https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white" alt="MySQL 8">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-2ea44f" alt="MIT License"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#security-model">Security model</a> ·
  <a href="#confidence-scoring">Confidence scoring</a> ·
  <a href="#api-reference">API</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="SECURITY.md">Security policy</a>
</p>

---

## Why NLQuery

- **Guardrails first.** The LLM is treated as untrusted input. Generated SQL passes a deterministic rule engine, then runs as a MySQL account that can only `SELECT` from business tables, inside a read-only transaction that is always rolled back.
- **Answers come with a confidence score.** Five independent signals (syntax, model confidence, back-translation, sanity checks, optional multi-query agreement) become one 0-100 score with explicit hallucination flags.
- **Bring your own database.** Point NLQuery at any MySQL database from the UI. Passwords are encrypted at rest, hosts are checked against SSRF, and every query still goes through the same guardrails.
- **Runs on free tiers.** OpenRouter, NVIDIA NIM and DeepSeek all speak the OpenAI API, so the client falls back from one to the next. Embeddings run locally on CPU.

## Features

<table>
<tr>
<td valign="top" width="50%">

**Query engine**
- Natural language to MySQL with structured output (`instructor`)
- Embedding-based table filter (`all-MiniLM-L6-v2`): only relevant tables reach the prompt
- Schema context with types, keys, sample values and date ranges
- Clarification flow: ambiguous questions return 2-3 interpretations with example SQL
- `EXPLAIN` plan captured for every query

</td>
<td valign="top" width="50%">

**Safety**
- Deterministic SQL guardrails; every block is logged to `guardrail_log`
- Read-only MySQL account with table-level grants
- Read-only, always-rolled-back transactions and a hard execution timeout
- Rate limiting, CORS allowlist, security headers, session-id validation
- Content Security Policy with a per-request script nonce in the UI

</td>
</tr>
<tr>
<td valign="top">

**Validation**
- Back-translation: the SQL is turned back into a question and compared by cosine similarity
- Rule-based and LLM-based result sanity checks
- Optional multi-query agreement: an alternative SQL is executed and compared
- Weighted confidence score with hallucination flags

</td>
<td valign="top">

**Product**
- Next.js 16 / React 19 / Tailwind 4 UI: schema explorer, SQL viewer, results table, confidence gauge, history
- Saved MySQL connections per session with Fernet-encrypted passwords
- Feedback on answers; correct answers are stored as few-shot candidates
- 50-case golden evaluation suite

</td>
</tr>
</table>

## Architecture

<p align="center">
  <img src="docs/diagrams/architecture.svg" alt="NLQuery architecture: Next.js browser UI, FastAPI middleware and routes, query engine, LLM providers, MySQL accounts and user-supplied databases" width="100%">
</p>

- The **browser** calls the API directly with JSON and a per-session `X-Session-ID` header.
- Every request crosses the **middleware** first: CORS allowlist, security headers, rate limiter, session-id validation.
- `/v1/query` drives the **query engine**: the generator prompts the model with the filtered schema, the guardrails decide whether the SQL may run, the executor runs it read-only and the validator scores the result.
- The **LLM client** wraps OpenRouter, NVIDIA NIM and DeepSeek behind one OpenAI-compatible interface with retries and a provider fallback chain.
- **MySQL 8** has two accounts: `nlquery_app` owns the application tables, and `nlquery_readonly` is the only account that runs user queries and can read business tables only. Saved external databases are reached through the **connection manager**.

> The diagrams are Excalidraw drawings. Open any `docs/diagrams/*.excalidraw` file at [excalidraw.com](https://excalidraw.com) to edit it.

## How a query flows

<p align="center">
  <img src="docs/diagrams/query-pipeline.svg" alt="Query pipeline: question, table filter, prompt, LLM output, ambiguity check, guardrails, execution, validation, confidence score, response" width="100%">
</p>

1. **Question.** The user asks something like *"Top 5 customers by revenue?"*
2. **Table filter.** The question is embedded and compared with cached table embeddings (one cache per database), so only the relevant tables go to the model.
3. **Prompt.** Filtered schema with sample values and date ranges, few-shot examples and the rules, including *SELECT only*.
4. **Structured output.** The model returns `sql`, `explanation`, `confidence_raw` and `ambiguities` as validated JSON.
5. **Ambiguity check.** If the question can be read several ways, the API returns interpretations with example SQL instead of guessing.
6. **Guardrails.** Any failed rule blocks the query. The reason is shown to the user and logged to `guardrail_log`; nothing is executed.
7. **Execution.** Read-only transaction, `MAX_EXECUTION_TIME`, `EXPLAIN` plan and a row cap.
8. **Validation.** Back-translation similarity, sanity checks and, when enabled, multi-query agreement.
9. **Confidence.** The signals are combined into a 0-100 score with flags.
10. **Response.** SQL, explanation, rows and score are returned and saved to `query_history`.

## Security model

The guardrails are the core of the project, and no layer is trusted on its own: the guardrails assume the model can be manipulated, the database grants assume the guardrails can be bypassed, and the UI assumes the data can be hostile.

<p align="center">
  <img src="docs/diagrams/guardrails.svg" alt="Six defense-in-depth layers: input validation and rate limit, prompt rules, deterministic SQL guardrails, database layer, post-execution validation, frontend" width="100%">
</p>

### SQL guardrails (`backend/sql/guardrails.py`)

Every SQL statement, generated or typed by hand, passes these checks before it reaches a database. The first failure stops the query and writes an entry to `guardrail_log`.

| Rule | What it blocks or changes | Example |
|------|---------------------------|---------|
| Comment stripping | `--`, `#` and `/* */` comments are removed before any other check. String-aware: text inside quoted literals is left intact | `SELECT 1 -- ; DROP TABLE orders` |
| Executable comments | MySQL version comments, which the server would execute | `SELECT /*!50000 SLEEP(5) */ 1` |
| Single read-only statement | Anything that is not `SELECT` or `WITH ... SELECT` | `SHOW GRANTS`, `SET @x = 1`, `CALL p()` |
| DDL block | `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, `RENAME` | `DROP TABLE customers` |
| DML block | `INSERT`, `UPDATE`, `DELETE`, `REPLACE`, `MERGE` | `DELETE FROM orders` |
| Multiple statements | Stacked queries | `SELECT 1; DROP TABLE orders` |
| Dangerous functions | `LOAD_FILE`, `SLEEP`, `BENCHMARK`, `GET_LOCK`, `UPDATEXML`, `EXTRACTVALUE` and similar | `SELECT LOAD_FILE('/etc/passwd')` |
| `INTO` and locking clauses | `INTO OUTFILE`, `INTO DUMPFILE`, `INTO @var`, `FOR UPDATE`, `LOCK IN SHARE MODE` | `SELECT * FROM customers INTO OUTFILE '/tmp/x'` |
| Variables | User and system variables, including assignments | `SELECT @@version`, `SELECT @a := 1` |
| Restricted tables | System schemas (`information_schema`, `mysql`, `performance_schema`, `sys`), NLQuery's own tables, other databases, and any table that is not in the selected database's schema (allowlist parsed with `sqlglot`) | `SELECT * FROM mysql.user`, `SELECT * FROM database_connections` |
| Subquery depth | More than 3 levels of nested `SELECT` | four nested subqueries |
| Automatic `LIMIT` and row cap | A missing top-level `LIMIT` is added and a larger one is lowered to `MAX_ROWS` (default 1000); the executor never reads more than `MAX_ROWS` rows either | `SELECT * FROM orders LIMIT 100000000` runs as `... LIMIT 1000` |

### Database-level protections

| Protection | Effect |
|------------|--------|
| Two MySQL accounts | `nlquery_app` reads and writes the application tables (`query_history`, `query_feedback`, `guardrail_log`, `few_shot_candidates`, `database_connections`). `nlquery_readonly` runs user queries through the `nlquery_reader` role, which has table-level `SELECT` on the business tables only (`backend/database/grants.sql`). A query that slipped past the guardrails still could not write, read the application tables or see saved credentials. |
| Read-only transactions | Every query runs in a `READ ONLY` transaction that is rolled back afterwards, on the built-in database and on saved ones. |
| Execution timeout | `MAX_EXECUTION_TIME` is set from `QUERY_TIMEOUT_SECONDS` (default 30 s). |
| Saved connections | Every address a host resolves to is checked (loopback, link-local and cloud metadata, multicast, reserved, NLQuery's own database, and private ranges when `ALLOW_PRIVATE_DB_HOSTS=false`). The connection is pinned to the checked IP and re-checked on every use, so DNS cannot be switched afterwards. URLs are built with `URL.create` and `LOCAL INFILE` is off, so no field can inject driver options. Passwords are encrypted with Fernet (`ENCRYPTION_KEY`, comma-separated keys for rotation) and never returned by the API. Connections are scoped to the session that created them. |
| Least-privilege containers | Backend and frontend run as non-root users with `no-new-privileges`; published ports are bound to `127.0.0.1`. |

> Running NLQuery on a shared network? Set `ALLOW_PRIVATE_DB_HOSTS=false` and put an authenticating reverse proxy in front of it. [SECURITY.md](SECURITY.md) describes the threat model.

## Confidence scoring

<p align="center">
  <img src="docs/diagrams/confidence-scoring.svg" alt="Five weighted signals combined into an overall confidence score from 0 to 100, with flags" width="100%">
</p>

| Signal | Weight | How it is measured |
|--------|:------:|--------------------|
| Syntax validity | 0.20 | `sqlparse` finds exactly one `SELECT` statement: 1, otherwise 0 |
| Generation confidence | 0.20 | `confidence_raw` reported by the model |
| Back-translation alignment | 0.25 | The SQL is translated back into a question; cosine similarity with the original question |
| Sanity check | 0.20 | Rule-based and LLM checks on the result (row counts, negative amounts, null-heavy columns, empty results); -0.2 per issue |
| Multi-query agreement | 0.15 | An alternative SQL is generated, guarded, executed and compared with the first. 0.5 (neutral) when disabled |

`overall = 100 × Σ (weight × signal)`. The UI reads 75 and above as high confidence, 50-74 as medium and below 50 as low.

Flags are attached to the answer when `confidence_raw < 0.5` (low LLM confidence), back-translation `< 0.6` (possible hallucination), sanity `< 0.6`, or multi-query agreement `< 0.3`.

## Quick start

**Requirements:** Docker with Compose v2, and an API key for at least one provider: [OpenRouter](https://openrouter.ai), [NVIDIA NIM](https://build.nvidia.com) or [DeepSeek](https://platform.deepseek.com).

```bash
git clone https://github.com/anascherif/NlQuery.git
cd NlQuery

cp .env.example .env          # or: make env
make keygen                   # prints a Fernet key: paste it into ENCRYPTION_KEY
```

Edit `.env`: replace every `change-me` password and set at least one of `OPENROUTER_API_KEY`, `NVIDIA_API_KEY` or `DEEPSEEK_API_KEY`. Without `make`, generate the key with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Start the stack:

```bash
make up                       # same as: docker compose up --build -d
```

| URL | What |
|-----|------|
| http://localhost:3000 | Web UI |
| http://localhost:8000/docs | Interactive API docs (Swagger UI) |
| http://localhost:8000/health | Health check |

On first boot MySQL creates the read-only user, loads the sample e-commerce dataset (`customers`, `products`, `orders`) and applies the grants. All published ports are bound to `127.0.0.1`, so nothing is reachable from other machines.

<details>
<summary><b>Make targets</b></summary>

| Target | Description |
|--------|-------------|
| `make env` | Create `.env` from `.env.example` (never overwrites) |
| `make keygen` | Print a new Fernet key for `ENCRYPTION_KEY` |
| `make up` / `make down` | Build and start / stop the stack (data volumes are kept) |
| `make restart`, `make ps`, `make logs` | Restart services, show status and health, follow logs |
| `make seed` | Reload the sample data and grants into the running MySQL container |
| `make eval` | Run the golden-query evaluation against the running backend |
| `make test` | Run the backend unit tests |
| `make lint` / `make fmt` | Ruff and ESLint / format the backend |
| `make audit` | `pip-audit` and `npm audit` |
| `make dev-backend`, `make dev-frontend` | Run either side locally with hot reload |
| `make clean` | Remove containers, volumes, local images and caches |

</details>

<details>
<summary><b>Upgrading a database created by an older version</b></summary>

Older versions created the database accounts with fixed passwords and gave the read-only account `SELECT` on the whole `nlquery` database, including NLQuery's own tables. On an existing data volume, run this once as root (then set the new passwords in `.env`):

```sql
REVOKE SELECT ON nlquery.* FROM 'nlquery_readonly'@'%';
ALTER USER 'nlquery_readonly'@'%' IDENTIFIED BY '<new read-only password>';
ALTER USER 'nlquery_app'@'%' IDENTIFIED BY '<new app password>';
CREATE ROLE IF NOT EXISTS 'nlquery_reader';
GRANT 'nlquery_reader' TO 'nlquery_readonly'@'%';
SET DEFAULT ROLE 'nlquery_reader' TO 'nlquery_readonly'@'%';
SOURCE backend/database/grants.sql;
```

Or start fresh with `make clean && make up`, which recreates the volume.
</details>

## Local development without Docker

You need Python 3.11, Node.js 22 and a local MySQL 8.

```bash
cp .env.example .env     # set MYSQL_HOST=localhost, the passwords, ENCRYPTION_KEY and an LLM key

# Creates the database, loads the sample data, creates the app and read-only
# users from .env, applies the grants, then starts the API on 127.0.0.1:8000
python setup_local.py --reload
```

`setup_local.py` reads the MySQL root password from `MYSQL_ROOT_PASSWORD` or prompts for it, and hands it to the `mysql` client through the environment, never on the command line. Other flags: `--no-start` (database only), `--skip-seed`, `--host`, `--port`, `--mysql-bin`, `--api-host`, `--api-port`.

To run the backend yourself:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload    # or: make dev-backend
```

Frontend, in a second terminal:

```bash
cd frontend
npm ci
npm run dev                                                         # or: make dev-frontend
```

## Configuration

Settings are read from `.env` (see [`.env.example`](.env.example)). Docker Compose refuses to start while a required value is empty.

| Variable | Default | Description |
|----------|---------|-------------|
| `MYSQL_HOST` | `mysql` | MySQL host: `mysql` with Compose, `localhost` for a local server |
| `MYSQL_PORT` | `3306` | MySQL port |
| `MYSQL_DATABASE` | `nlquery` | Database name |
| `MYSQL_ROOT_PASSWORD` | *required* | Used only by the MySQL container and the setup scripts. The backend never receives it |
| `MYSQL_USER` | `nlquery_app` | Application account (application tables) |
| `MYSQL_PASSWORD` | *required* | Password of the application account |
| `MYSQL_READONLY_USER` | `nlquery_readonly` | Account that runs every user query |
| `MYSQL_READONLY_PASSWORD` | *required* | Password of the read-only account |
| `ENCRYPTION_KEY` | *required* | Fernet key for saved connection passwords. Changing it makes saved connections unreadable |
| `OPENROUTER_API_KEY` | | OpenRouter API key |
| `NVIDIA_API_KEY` | | NVIDIA NIM API key |
| `DEEPSEEK_API_KEY` | | DeepSeek API key. At least one of the three keys is required |
| `DEFAULT_PROVIDER` | `openrouter` | First provider in the fallback chain |
| `DEFAULT_MODEL` | `deepseek/deepseek-chat-v3-0324:free` | Default model |
| `ALLOW_CUSTOM_MODELS` | `false` | Allow clients to request models outside the built-in list |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-transformers model for table retrieval (pre-downloaded in the Docker image) |
| `EMBEDDING_CACHE_DIR` | `./cache/embeddings` | Where table embeddings are cached |
| `MAX_ROWS` | `1000` | Row cap and automatic `LIMIT` |
| `QUERY_TIMEOUT_SECONDS` | `30` | Query execution timeout |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated origins allowed to call the API |
| `RATE_LIMIT_PER_MINUTE` | `20` | LLM-backed queries per minute, per client IP and per session (`0` disables) |
| `ALLOW_PRIVATE_DB_HOSTS` | `true` | Allow saved connections to private network addresses. Set to `false` on any shared or internet-facing deployment |
| `LOG_LEVEL` | `INFO` | Backend log level |
| `ENABLE_DOCS` | `true` | Serve the interactive API docs at `/docs` |
| `WEB_CONCURRENCY` | `1` | Uvicorn workers in the backend container (rate limits and the embedding model are per process) |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | API URL built into the browser bundle; must be reachable from the browser |

### LLM providers

| Provider | Base URL | Default model |
|----------|----------|---------------|
| OpenRouter | `https://openrouter.ai/api/v1` | `deepseek/deepseek-chat-v3-0324:free` |
| NVIDIA NIM | `https://integrate.api.nvidia.com/v1` | `meta/llama-3.3-70b-instruct` |
| DeepSeek | `https://api.deepseek.com` | `deepseek-chat` |

The default provider is tried first, then every other configured provider in order. Each provider gets up to 3 attempts with exponential backoff.

## API reference

Interactive documentation is served at `/docs`.

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/v1/query` | Ask a question (or send `sql_override`); returns SQL, explanation, rows, guardrail result and confidence |
| `GET` | `/v1/schema` | Schema of the active database (`?connection_id=` for a saved connection) |
| `POST` | `/v1/schema/refresh` | Re-read the schema after it changed (drops cached schema and embeddings) |
| `GET` | `/v1/history` | Recent queries of the session (`?limit=`, 1-100, default 20) |
| `POST` | `/v1/feedback` | Mark an answer correct or incorrect; correct answers become few-shot candidates |
| `GET` | `/v1/connections` | List the session's saved connections (passwords are never returned) |
| `POST` | `/v1/connections` | Save a MySQL connection (the host is checked before it is stored) |
| `DELETE` | `/v1/connections/{id}` | Delete a saved connection |
| `POST` | `/v1/connections/{id}/test` | Test a saved connection |
| `POST` | `/v1/connections/{id}/set-default` | Make a connection the session default |
| `GET` | `/health` | Database and provider status |

**Sessions.** Requests to `/v1/*` carry an `X-Session-ID` header holding a UUID. The UI generates one per browser, and history and saved connections are scoped to it. Requests with a missing or malformed id are rejected.

**Rate limiting.** `/v1/query` is limited to `RATE_LIMIT_PER_MINUTE` requests per minute per client IP and per session; creating and testing connections has its own limit. Above that the API answers `429 Too Many Requests` with a `Retry-After` header.

**Models.** Clients may only pick models listed for a configured provider in `/health` (`ALLOW_CUSTOM_MODELS=true` lifts this), so nobody can spend your API key on paid models.

<details>
<summary><b>Example request</b></summary>

```bash
curl -s http://localhost:8000/v1/query \
  -H "Content-Type: application/json" \
  -H "X-Session-ID: $(python -c 'import uuid; print(uuid.uuid4())')" \
  -d '{"question": "Top 5 customers by total revenue", "enable_multi_query": false}'
```

</details>

## Testing and evaluation

```bash
make test        # backend unit tests (pytest); no database or API key needed
make lint        # ruff + eslint
make eval        # golden-query evaluation against the running stack
```

The evaluation suite (`backend/eval/golden_queries.json`) has 50 cases: simple selects, joins and aggregations (10 each), then date filters, ambiguous questions, unanswerable questions and dangerous requests (5 each). `run_evals.py` reports execution match, guardrail block rate, clarification rate, hallucination flags, average confidence and latency, and writes `backend/eval/eval_results.md`.

**Continuous integration** (`.github/workflows/ci.yml`) runs on every push to `main` and on every pull request:

| Job | Checks |
|-----|--------|
| Backend | `ruff check`, `pytest` |
| Frontend | `eslint`, `next build`, `tsc --noEmit` |
| Security | `gitleaks` secret scan, `pip-audit`, `npm audit` |
| Docker | `docker compose config`, backend and frontend image builds |

Dependabot keeps the pip, npm and GitHub Actions dependencies up to date.

## Deployment

<p align="center">
  <img src="docs/diagrams/deployment.svg" alt="Docker Compose deployment with frontend, backend and MySQL containers on a private network, loopback-only ports, and the CI pipeline" width="100%">
</p>

`docker-compose.yml` runs three containers on a private bridge network:

- **mysql** (`mysql:8.0`): first-boot scripts `00-users.sh` (read-only user), `10-seed.sql` (schema and sample data) and `99-grants.sql` (least-privilege grants), mounted read-only. Data lives in the `mysql_data` volume.
- **backend**: multi-stage Python image, non-root user, health check on `/health`, embedding model downloaded at build time, cache in the `embedding_cache` volume. Starts once MySQL is healthy.
- **frontend**: `next start` as the non-root `node` user. Starts once the backend is healthy.

To expose NLQuery beyond your machine, keep the loopback bindings and put a TLS-terminating reverse proxy with authentication in front of it, set `CORS_ORIGINS` and `NEXT_PUBLIC_API_URL` to the public origins, and set `ALLOW_PRIVATE_DB_HOSTS=false`.

## Project structure

```
.
├── backend/                 FastAPI service
│   ├── api/                 routes (query, schema, history, feedback, connections) and models
│   ├── database/            engines, schema extractor, connection manager, encryption, seed data
│   ├── llm/                 provider configs, unified client, prompt templates
│   ├── sql/                 generator, guardrails, executor, validator
│   ├── eval/                golden queries and evaluation runner
│   └── tests/               pytest suite
├── frontend/                Next.js 16 app
│   ├── app/                 layout, page, global styles
│   ├── components/          UI components
│   ├── lib/                 API client and helpers
│   └── proxy.ts             per-request Content Security Policy
├── docker/mysql/            MySQL init scripts
├── docs/                    banner and Excalidraw diagrams
├── .github/                 CI workflow and Dependabot
├── docker-compose.yml
├── Makefile
└── setup_local.py           local setup without Docker
```

## Roadmap

### Security
- [ ] Server-issued, signed sessions and user authentication instead of client-generated session ids
- [ ] Column-level data masking: mark sensitive columns (emails, phone numbers, salaries) per connection and redact them in results and in everything sent to the LLM
- [ ] Query cost guard: run `EXPLAIN` first and refuse queries whose estimated rows or full-table scans exceed a budget
- [ ] Tamper-evident audit log: hash-chain `guardrail_log` and query history so edits or deletions are detectable, with an audit view in the UI
- [ ] Envelope encryption for saved credentials through a KMS or Vault, replacing the single `ENCRYPTION_KEY`
- [ ] Prompt-injection test suite: hostile questions and poisoned sample values run in CI, and the build fails if any produces SQL that passes the guardrails and reads what it shouldn't

### Backend
- [ ] PostgreSQL support for saved connections
- [ ] Few-shot retrieval from verified feedback (`few_shot_candidates`)
- [ ] Live pipeline progress streamed to the UI with Server-Sent Events (generate, guardrails, execute, score)
- [ ] Result cache keyed by normalized SQL and a schema fingerprint, so repeated questions return instantly
- [ ] Redis-backed rate limiting and caches, so several backend workers share the same limits
- [ ] Background jobs for slow validation steps (multi-query agreement) with results pushed when ready

### System design
- [ ] Dialect layer with `sqlglot` so the same pipeline targets MySQL, PostgreSQL, SQLite and DuckDB
- [ ] Per-connection semantic layer: a YAML glossary of business metrics ("revenue", "active customer") that replaces the glossary hard-coded in the prompt
- [ ] Automatic schema change detection that refreshes cached schema and embeddings when a table changes
- [ ] Observability with OpenTelemetry traces per pipeline step and a Grafana dashboard for latency, blocks and confidence

### Workflow and DevOps
- [ ] Nightly evaluation run on the golden queries, with an accuracy badge and a regression alert in CI
- [ ] End-to-end browser tests (Playwright) for asking, blocking, clarifying and saving connections
- [ ] Pre-commit hooks for ruff, eslint and gitleaks
- [ ] Signed container images and an SBOM on every release
- [ ] One-command cloud deploy templates (Render or Fly.io) and a Helm chart

### Frontend and user experience
- [ ] Charts for query results, with the chart type picked from the shape of the data
- [ ] Follow-up questions in context ("now only for 2025", "split by country") that refine the previous query
- [ ] Saved queries and shareable read-only result links
- [ ] Interactive ER diagram of the schema, with click-to-ask on any table
- [ ] SQL editor with syntax highlighting and live guardrail warnings while typing
- [ ] Command palette (Ctrl/Cmd + K) for history, saved queries and connections
- [ ] Starter questions generated from the connected schema, so a new database is useful in one click
- [ ] Export to Excel and Parquet, and copy as a Markdown table
- [ ] Questions in French and Arabic, with a right-to-left interface

## Security

Please report vulnerabilities privately through [GitHub security advisories](https://github.com/anascherif/NlQuery/security/advisories/new), not in public issues. [SECURITY.md](SECURITY.md) covers supported versions, the threat model and what is in scope.

## Contributing

Contributions are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) has the development setup and the pull request checklist.

## License

[MIT](LICENSE) © 2026 Cherif Anas Abd Elmalek
