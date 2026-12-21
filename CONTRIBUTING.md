# Contributing to NLQuery

Thanks for taking the time to contribute. Bug reports, guardrail test cases, documentation fixes and features are all welcome.

## Ground rules

- **Guardrails are not optional.** A change that relaxes a guardrail, a database grant or a security header needs a clear justification and tests that show nothing unsafe gets through. Security issues go through [SECURITY.md](SECURITY.md), never through public issues.
- Keep pull requests focused: one change per PR is much easier to review.
- Never commit secrets. `.env` is git-ignored, and CI runs a secret scan on every push.

## Development setup

**Docker** (simplest):

```bash
cp .env.example .env     # fill in the change-me values and one LLM API key
make keygen              # paste the output into ENCRYPTION_KEY
make up
```

**Without Docker** (Python 3.11, Node.js 22, local MySQL 8):

```bash
python setup_local.py --no-start          # creates the database, users and grants from .env

cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd .. && make dev-backend                  # API on http://127.0.0.1:8000

make dev-frontend                          # UI on http://localhost:3000 (second terminal)
```

See the [README](README.md#local-development-without-docker) for details.

## Branches and commits

- Branch from `main` and name the branch after the change: `fix/guardrail-into-var`, `feat/postgres-connections`, `docs/api-table`.
- Write commit messages in the imperative mood with a type prefix, for example `fix: block INTO @var in guardrails` or `feat: add result charts`. Common types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`.

## Before you open a pull request

Run the same checks as CI:

```bash
make lint                                  # ruff (backend) + eslint (frontend)
make test                                  # pytest, no database or API key needed

cd frontend
npm run typecheck
npm run build
```

Also:

- **Guardrail changes** need tests in `backend/tests/` for the case you block *and* for a legitimate query that must still pass.
- **New settings** go into `.env.example`, `backend/config.py`, `docker-compose.yml` and the configuration table in the README.
- **Behaviour changes** that affect the diagrams: update the matching `docs/diagrams/*.excalidraw` file at [excalidraw.com](https://excalidraw.com) and export it again as SVG with the font embedded.
- **UI changes**: add a screenshot or a short recording to the pull request.

## Pull request checklist

- [ ] `make lint` and `make test` pass
- [ ] The frontend type check and build pass (for frontend changes)
- [ ] Tests cover the change
- [ ] Documentation and `.env.example` are updated where needed
- [ ] No secrets, personal data or generated build output are included

## Reporting bugs

Open an issue with what you did (the question, or the SQL), what you expected, what happened, and the relevant backend log lines with any secrets removed.

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
