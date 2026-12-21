# ─────────────────────────────────────────────────────────────
# NLQuery developer commands. Run `make` to list them.
# ─────────────────────────────────────────────────────────────

SHELL          := /bin/bash
.DEFAULT_GOAL  := help

COMPOSE        ?= docker compose
PYTHON         ?= python3
RUFF           ?= ruff
BACKEND_DIR    := backend
FRONTEND_DIR   := frontend
SEED_FILE      := $(BACKEND_DIR)/database/seed.sql
GRANTS_FILE    := $(BACKEND_DIR)/database/grants.sql

.PHONY: help env keygen up down restart ps logs seed eval test lint fmt audit \
        dev-backend dev-frontend clean

help: ## Show this help
	@awk 'BEGIN {FS = ":.*## "; printf "Usage: make \033[36m<target>\033[0m\n\n"} \
	     /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# ── Setup ────────────────────────────────────────────────────
env: ## Create .env from .env.example (never overwrites)
	@if [ -f .env ]; then echo ".env already exists, leaving it alone."; \
	else cp .env.example .env && echo "Created .env. Fill in the change-me values and run 'make keygen'."; fi

keygen: ## Print a new Fernet key for ENCRYPTION_KEY
	@$(PYTHON) -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"

# ── Docker stack ─────────────────────────────────────────────
up: ## Build and start MySQL, backend and frontend
	$(COMPOSE) up --build -d
	@echo "Frontend: http://localhost:3000   API: http://localhost:8000/docs"

down: ## Stop the stack (keeps data volumes)
	$(COMPOSE) down

restart: ## Restart all services
	$(COMPOSE) restart

ps: ## Show service status and health
	$(COMPOSE) ps

logs: ## Follow logs from all services
	$(COMPOSE) logs -f --tail=200

seed: ## Reload sample data (and grants) into the running MySQL container
	@test -f $(SEED_FILE) || { echo "Missing $(SEED_FILE)"; exit 1; }
	@# The root password stays inside the container: it is read from the
	@# container env into MYSQL_PWD, so it never appears on a command line.
	@{ cat $(SEED_FILE); if [ -f $(GRANTS_FILE) ]; then cat $(GRANTS_FILE); fi; } | \
	  $(COMPOSE) exec -T mysql sh -c 'MYSQL_PWD="$$MYSQL_ROOT_PASSWORD" exec mysql -uroot "$$MYSQL_DATABASE"'
	@echo "Database reseeded."

eval: ## Run the golden-query evaluation suite against the running backend
	$(COMPOSE) exec backend python -m eval.run_evals

# ── Quality ──────────────────────────────────────────────────
test: ## Run backend unit tests locally
	cd $(BACKEND_DIR) && $(PYTHON) -m pytest -q

lint: ## Lint backend (ruff) and frontend (eslint, when configured)
	$(RUFF) check $(BACKEND_DIR)
	@cd $(FRONTEND_DIR) && if ls eslint.config.* .eslintrc* >/dev/null 2>&1; then npm run lint; \
	else echo "No ESLint config in $(FRONTEND_DIR)/, skipping frontend lint."; fi

fmt: ## Format backend code and apply safe lint fixes
	$(RUFF) format $(BACKEND_DIR)
	$(RUFF) check --fix $(BACKEND_DIR)

audit: ## Audit Python and npm dependencies for known vulnerabilities
	$(PYTHON) -m pip_audit -r $(BACKEND_DIR)/requirements.txt
	cd $(FRONTEND_DIR) && npm audit --audit-level=high --omit=dev

# ── Local development (no Docker) ────────────────────────────
dev-backend: ## Run the API locally with hot reload
	cd $(BACKEND_DIR) && $(PYTHON) -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload

dev-frontend: ## Run the Next.js dev server
	cd $(FRONTEND_DIR) && npm run dev

# ── Cleanup ──────────────────────────────────────────────────
clean: ## Remove containers, volumes, local images and caches
	$(COMPOSE) down -v --remove-orphans --rmi local
	find $(BACKEND_DIR) -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache \) -prune -exec rm -rf {} +
	rm -rf $(BACKEND_DIR)/cache $(FRONTEND_DIR)/.next
