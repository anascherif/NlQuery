# syntax=docker/dockerfile:1.7
# ─────────────────────────────────────────────────────────────
# NLQuery backend image (FastAPI + sentence-transformers)
#
#   docker build -t nlquery-backend ./backend
#   docker build --build-arg EMBEDDING_MODEL=all-MiniLM-L12-v2 ...
# ─────────────────────────────────────────────────────────────

ARG PYTHON_VERSION=3.11

# ── Stage 1: build a self-contained virtualenv ───────────────
FROM python:${PYTHON_VERSION}-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

# CPU-only PyTorch keeps the image several GB smaller than the default
# CUDA build. Override with --build-arg TORCH_INDEX_URL=... if you need GPU.
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

# Pin torch with --build-arg TORCH_VERSION=2.x.y for reproducible builds;
# empty means the newest CPU build compatible with sentence-transformers.
ARG TORCH_VERSION=""

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
COPY requirements.txt .
# hadolint ignore=DL3013
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir --index-url "${TORCH_INDEX_URL}" "torch${TORCH_VERSION:+==${TORCH_VERSION}}" \
 && pip install --no-cache-dir -r requirements.txt

# ── Stage 2: runtime ─────────────────────────────────────────
FROM python:${PYTHON_VERSION}-slim AS runtime

ARG EMBEDDING_MODEL=all-MiniLM-L6-v2
ARG APP_UID=10001
ARG APP_GID=10001

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PATH="/opt/venv/bin:$PATH" \
    HF_HOME=/home/app/.cache/huggingface \
    EMBEDDING_MODEL=${EMBEDDING_MODEL} \
    EMBEDDING_CACHE_DIR=/app/cache/embeddings \
    WEB_CONCURRENCY=1

RUN groupadd --system --gid "${APP_GID}" app \
 && useradd --system --uid "${APP_UID}" --gid app --home-dir /home/app --create-home --shell /usr/sbin/nologin app \
 && mkdir -p /app/cache/embeddings "${HF_HOME}" \
 && chown -R app:app /app /home/app

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
USER app

# Bake the embedding model into the image so the first request does not
# have to download it. The cache lives in the app user's home.
RUN python -c "import os; from sentence_transformers import SentenceTransformer; SentenceTransformer(os.environ['EMBEDDING_MODEL'])"

COPY --chown=app:app . .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD ["python", "-c", "import sys, urllib.request; r = urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4); sys.exit(0 if r.status == 200 else 1)"]

# Worker count comes from WEB_CONCURRENCY (read natively by uvicorn).
# For local hot reload use `make dev-backend` or `python setup_local.py --reload`.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
