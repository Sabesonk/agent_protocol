# agent-chat-ui Dockerfile (U012)
# Expects the agent-chat-ui source to be present in this directory.
# Clone first: git clone https://github.com/langchain-ai/agent-chat-ui ui/agent-chat-ui
#
# Build arg allows overriding the API URL at image build time.
ARG NEXT_PUBLIC_API_URL=http://localhost:2026
ARG NEXT_PUBLIC_ASSISTANT_ID=chat

FROM node:20-alpine AS base
RUN corepack enable && corepack prepare pnpm@latest --activate

# ── Install dependencies ───────────────────────────────────────────────────
FROM base AS deps
WORKDIR /app
COPY package.json pnpm-lock.yaml* ./
RUN pnpm install --frozen-lockfile

# ── Build ──────────────────────────────────────────────────────────────────
FROM base AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# Inject the API URL at build time (NEXT_PUBLIC_* baked into the bundle)
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_ASSISTANT_ID
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_ASSISTANT_ID=$NEXT_PUBLIC_ASSISTANT_ID
RUN pnpm build

# ── Runner ─────────────────────────────────────────────────────────────────
FROM base AS runner
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
EXPOSE 3000
CMD ["node", "server.js"]
