# Security policy

NLQuery turns untrusted text into SQL and runs it against a real database, so security reports are taken seriously and handled first.

## Reporting a vulnerability

**Please do not open a public issue for security problems.**

Report privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability** ([direct link](https://github.com/anascherif/NlQuery/security/advisories/new)). Include:

- what an attacker can do, and under which configuration
- steps or a request that reproduces it (a guardrail bypass is best shown as the exact SQL or question)
- the commit or version you tested

You can expect an acknowledgement within 72 hours and a first assessment within 7 days. Fixes are released as soon as they are ready, and the advisory is published afterwards with credit to the reporter, unless you prefer to stay anonymous.

## Supported versions

| Version | Supported |
|---------|-----------|
| `main` (latest commit) | Yes |
| Older commits and forks | No |

NLQuery has no versioned releases yet. Security fixes land on `main`.

## Threat model

### Assets

- Data in the connected MySQL databases (the built-in sample database and any saved connection)
- Saved connection credentials (Fernet-encrypted in `database_connections`)
- LLM provider API keys and `ENCRYPTION_KEY` (environment only, never stored in the database)
- Availability of the API and of the connected databases

### Trust boundaries

| Input | Treated as |
|-------|-----------|
| The user's question | Untrusted. It can contain prompt injection |
| SQL produced by the LLM | Untrusted. It can be wrong or manipulated through the prompt |
| `sql_override` sent by a client | Untrusted. It goes through exactly the same guardrails |
| Rows returned by a database | Untrusted. Rendered as text, never as HTML |
| Hosts in saved connections | Untrusted. Resolved and checked against SSRF before use |

### Controls

1. **Input layer**: request schema validation, `X-Session-ID` must be a UUID, per-client rate limiting with `429` and `Retry-After`, CORS allowlist, security headers.
2. **Prompt rules**: the model is instructed to produce `SELECT` statements only. This is a convenience, not a control: everything after it assumes the prompt can be bypassed.
3. **Deterministic SQL guardrails** (`backend/sql/guardrails.py`): string-aware comment stripping, executable-comment blocking, a single read-only `SELECT`/`WITH` statement only, DDL and DML blocking, stacked-statement blocking, dangerous-function blocking (`LOAD_FILE`, `SLEEP`, `BENCHMARK`, `GET_LOCK`, `UPDATEXML`, ...), `INTO` and locking-clause blocking, restricted system schemas and application tables, a subquery depth limit and an automatic `LIMIT`. Blocked queries are logged to `guardrail_log` and never executed.
4. **Database layer**: user queries run as `nlquery_readonly`, which only has table-level `SELECT` on the business tables, inside a `READ ONLY` transaction that is always rolled back, with `MAX_EXECUTION_TIME`. Saved connections use the same read-only transactions, are pinned to the IP address that passed the SSRF check, and store passwords encrypted with Fernet.
5. **Validation**: back-translation, sanity checks and optional multi-query agreement produce a confidence score and flags, so a wrong answer is visible as such.
6. **Frontend**: React escapes all values, and a per-request nonce-based Content Security Policy with `frame-ancestors 'none'` is sent on every page.
7. **Deployment**: non-root containers with `no-new-privileges`, ports bound to `127.0.0.1`, the MySQL root password never reaches the backend, CI runs secret scanning and dependency audits.

### Known limitations

- **Sessions are not authentication.** The session id is created in the browser. It separates the data of different browsers but does not prove who a user is. Do not expose NLQuery to untrusted users without an authenticating reverse proxy in front of it.
- **Private database hosts are allowed by default** (`ALLOW_PRIVATE_DB_HOSTS=true`) so that local development works. Set it to `false` on any shared or internet-facing deployment.
- **Data shared with LLM providers.** Schema details, sample values and, for sanity checks, a few result rows are sent to the configured provider. Do not connect databases whose contents may not leave your infrastructure.
- **Read-only does not mean cheap.** Timeouts, row caps and rate limits bound the cost of a query, but a connected production database should still be a replica or a dedicated read-only user.

## In scope

- Any way to run a non-`SELECT` statement, write data, read a restricted schema or table, or bypass the guardrails
- Reading or modifying another session's history or saved connections
- Recovering saved passwords or API keys
- SSRF through saved connections
- Script injection in the UI
- Container escapes or privilege issues in the provided Docker setup

## Out of scope

- Wrong or low-quality SQL that the guardrails correctly allow (please open a normal issue)
- Attacks that require a deployment which ignores the warnings above (public exposure without authentication, `ALLOW_PRIVATE_DB_HOSTS=true` on a shared network)
- Rate limits of the third-party LLM providers
- Vulnerabilities in dependencies with no demonstrated impact on NLQuery (Dependabot and the CI audits track these)
