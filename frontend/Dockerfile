# syntax=docker/dockerfile:1.7
# ─────────────────────────────────────────────────────────────
# NLQuery frontend image (Next.js, production build)
#
#   docker build --build-arg NEXT_PUBLIC_API_URL=https://api.example.com \
#     -t nlquery-frontend ./frontend
#
# NEXT_PUBLIC_* values are inlined into the client bundle at build time,
# so changing the API URL means rebuilding the image.
# ─────────────────────────────────────────────────────────────

ARG NODE_VERSION=22

# ── Stage 1: full dependency tree (needed for the build) ─────
FROM node:${NODE_VERSION}-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# ── Stage 2: production-only dependencies for the runtime ────
FROM node:${NODE_VERSION}-alpine AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund \
 && npm cache clean --force

# ── Stage 3: build ───────────────────────────────────────────
FROM node:${NODE_VERSION}-alpine AS builder
WORKDIR /app

ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL} \
    NEXT_TELEMETRY_DISABLED=1 \
    NODE_ENV=production

COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN mkdir -p public && npm run build

# ── Stage 4: runtime ─────────────────────────────────────────
FROM node:${NODE_VERSION}-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000

COPY --chown=node:node package.json next.config.mjs ./
COPY --from=prod-deps --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/public ./public
COPY --from=builder --chown=node:node /app/.next ./.next

USER node

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:3000/').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"]

CMD ["node_modules/.bin/next", "start", "--hostname", "0.0.0.0", "--port", "3000"]
