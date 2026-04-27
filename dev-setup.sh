#!/bin/bash
# Dev setup: start the dev stack and seed it with the demo database.

set -e

COMPOSE_FILES="-f docker-compose.yml -f docker-compose.dev.yml"
CONTAINER="ucm"
HEALTH_URL="https://localhost:${UCM_HTTPS_PORT:-8443}/api/health"
MAX_WAIT=120

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

step() { echo -e "${GREEN}==>${NC} $*"; }
warn() { echo -e "${YELLOW}warn:${NC} $*"; }
die()  { echo -e "${RED}error:${NC} $*" >&2; exit 1; }

# ── 1. Bring up the dev stack ────────────────────────────────────────────────
step "Starting dev stack..."
docker compose $COMPOSE_FILES up -d --build

# ── 2. Wait for the backend to be healthy ────────────────────────────────────
step "Waiting for backend (up to ${MAX_WAIT}s)..."
elapsed=0
until curl -sf -k "$HEALTH_URL" > /dev/null 2>&1; do
    if [ "$elapsed" -ge "$MAX_WAIT" ]; then
        die "Backend did not become healthy within ${MAX_WAIT}s."
    fi
    sleep 3
    elapsed=$((elapsed + 3))
done
echo "   Backend ready after ${elapsed}s."

# ── 3. Seed the demo database ────────────────────────────────────────────────
step "Seeding demo database..."
docker exec "$CONTAINER" python3 /opt/ucm/backend/scripts/create_demo_db.py

# ── 4. Summary ───────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}Dev environment ready.${NC}"
echo "   App:      https://localhost:${UCM_HTTPS_PORT:-8443}"
echo "   Frontend: http://localhost:5173"
echo "   Mailhog:  http://localhost:8025"
echo "   Login:    admin / admin"
