# =============================================================================
# Dockerfile — uis (Interfaces: landing, backoffice, talent-pipeline-tracker)
# =============================================================================
# Build: docker build -t healthcore-uis -f uis/Dockerfile uis/
# Run:   docker run -p 3000:3000 -p 3001:3001 -p 3002:3002 healthcore-uis
# =============================================================================

FROM node:20-slim

# Install `serve` globally for the static landing site
RUN npm install -g serve

WORKDIR /uis

# --------------------------------------------------------------------------
# backoffice (Next.js) — install dependencies via npm ci (uses lockfile)
# --------------------------------------------------------------------------
WORKDIR /uis/backoffice
COPY backoffice/package.json backoffice/package-lock.json ./
RUN npm ci

# --------------------------------------------------------------------------
# talent-pipeline-tracker (Next.js) — install dependencies via npm ci
# --------------------------------------------------------------------------
WORKDIR /uis/talent-pipeline-tracker
COPY talent-pipeline-tracker/package.json talent-pipeline-tracker/package-lock.json ./
RUN npm ci

# --------------------------------------------------------------------------
# Copy remaining app code
# --------------------------------------------------------------------------
WORKDIR /uis
COPY . .

# --------------------------------------------------------------------------
# Entrypoint
# --------------------------------------------------------------------------
COPY start.sh /uis/start.sh
RUN chmod +x /uis/start.sh

EXPOSE 3000 3001 3002

CMD ["sh", "/uis/start.sh"]