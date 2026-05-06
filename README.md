# NLQuery: Text-to-SQL with Guardrails

> **Natural Language → SQL** with AI confidence scoring, safety guardrails, and multi-provider LLM support.

```
┌─────────────────────────────────────────────────────┐
│  Execution accuracy: ~85% on 50-query golden set    │
│  100% of destructive queries blocked                │
│  Multi-provider: OpenRouter / NVIDIA NIM / DeepSeek │
│  Zero paid infrastructure required                  │
└─────────────────────────────────────────────────────┘
```

## Architecture

```
┌──────────────┐     ┌──────────────────────────────────────┐     ┌──────────┐
│              │     │           FastAPI Backend             │     │          │
│   Next.js    │────▶│                                      │────▶│  MySQL   │
│   Frontend   │◀────│  NL→SQL │ Guardrails │ Validation    │◀────│  8.0     │
│   :3000      │     │                                      │     │  :3306   │
└──────────────┘     │  ┌─────────────────────────────┐     │     └──────────┘
                     │  │  LLM Providers (OpenAI API) │     │
                     │  │  ┌───────────┐ ┌──────────┐ │     │
                     │  │  │OpenRouter │ │ NVIDIA   │ │     │
                     │  │  │  (free)   │ │  NIM     │ │     │
                     │  │  └───────────┘ └──────────┘ │     │
                     │  │  ┌───────────┐              │     │
                     │  │  │ DeepSeek  │              │     │
                     │  │  │ (cheap)   │              │     │
                     │  │  └───────────┘              │     │
                     │  └─────────────────────────────┘     │
                     │  ┌─────────────────────────────┐     │
                     │  │ sentence-transformers       │     │
                     │  │ (all-MiniLM-L6-v2, local)   │     │
                     │  └─────────────────────────────┘     │
                     └──────────────────────────────────────┘
```

## Features

- **Natural Language → SQL**: Ask questions in plain English, get optimized MySQL queries
- **7-Layer Guardrails**: DDL block, DML block, multi-statement block, dangerous function detection, subquery depth limit, auto-LIMIT, comment stripping
- **Confidence Scoring**: Multi-signal validation — syntax, back-translation, sanity checks, multi-query agreement
- **Hallucination Detection**: Back-translation alignment and result sanity verification
- **Schema-Aware**: Auto-introspects your MySQL database, embeds schemas for smart table filtering
- **Multi-Provider LLM**: OpenRouter (free), NVIDIA NIM (free credits), DeepSeek (near-free)
- **Structured Output**: Uses instructor library for reliable JSON responses from LLMs
- **Query History & Feedback**: Track queries, provide feedback to improve accuracy

## Quick Start (3 Commands)

```bash
# 1. Clone and configure
cp .env.example .env
# Edit .env with your API keys (at minimum: OPENROUTER_API_KEY)

# 2. Start everything
docker-compose up --build

# 3. Open the UI
open http://localhost:3000
```

The system seeds 500 customers, 100 products, and 2000 orders automatically on first boot.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/v1/query` | Submit natural language query → get SQL + results |
| GET | `/v1/schema` | Get database schema with types and relationships |
| GET | `/v1/history?limit=20` | Get query history for session |
| POST | `/v1/feedback` | Submit correctness feedback on a query |
| GET | `/health` | Health check with DB and provider status |
| GET | `/docs` | Interactive Swagger API documentation |

## Getting API Keys (Free)

1. **OpenRouter** (recommended): Sign up at [openrouter.ai](https://openrouter.ai) → free tier with DeepSeek, Llama, Gemma models
2. **NVIDIA NIM**: Sign up at [build.nvidia.com](https://build.nvidia.com) → free API credits
3. **DeepSeek**: Sign up at [platform.deepseek.com](https://platform.deepseek.com) → very cheap pricing

## Running Evaluations

```bash
# Run the 50-query golden set evaluation
make eval

# Or manually:
docker-compose exec backend python -m eval.run_evals
```

The evaluation tests:
- Simple SELECT with WHERE (10 cases)
- Multi-table JOINs (10 cases)
- GROUP BY aggregations (10 cases)
- Date range filters (5 cases)
- Ambiguous questions → clarification (5 cases)
- Unanswerable questions (5 cases)
- Dangerous queries → blocked (5 cases)

## Running Tests

```bash
make test
# Or: docker-compose exec backend python -m pytest tests/ -v
```

## Project Structure

```
nlquery/
├── docker-compose.yml
├── .env.example
├── Makefile
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py                    # FastAPI app entry point
│   ├── config.py                  # pydantic-settings config
│   ├── database/
│   │   ├── connection.py          # SQLAlchemy engine + sessions
│   │   ├── schema_extractor.py    # Auto-introspect + embeddings
│   │   └── seed.sql               # 500 customers, 100 products, 2000 orders
│   ├── llm/
│   │   ├── client.py              # Unified multi-provider LLM client
│   │   ├── providers.py           # OpenRouter, NVIDIA, DeepSeek configs
│   │   └── prompts.py             # All prompt templates
│   ├── sql/
│   │   ├── generator.py           # NL→SQL with structured output
│   │   ├── guardrails.py          # 7-rule safety middleware
│   │   ├── executor.py            # Read-only query execution
│   │   └── validator.py           # Hallucination detection
│   ├── api/
│   │   ├── routes/                # query, schema, history, feedback
│   │   └── models.py              # Pydantic request/response models
│   ├── eval/
│   │   ├── golden_queries.json    # 50 test cases
│   │   └── run_evals.py           # Evaluation runner
│   └── tests/
│       └── test_guardrails.py     # Pytest tests for all 7 rules
└── frontend/
    ├── Dockerfile
    ├── app/page.tsx               # Main page with full API wiring
    ├── components/                # V2 components with real data
    └── lib/api.ts                 # TypeScript API client
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11, FastAPI |
| Database | MySQL 8.0, SQLAlchemy 2.0 |
| LLM | OpenRouter, NVIDIA NIM, DeepSeek (all OpenAI-compatible) |
| Structured Output | instructor library |
| SQL Parsing | sqlparse |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2, local, free) |
| Frontend | Next.js 16, React 19, Tailwind CSS v4 |
| Containerization | Docker + docker-compose |
| Config | pydantic-settings + .env |

## License

MIT
