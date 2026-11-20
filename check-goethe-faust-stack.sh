#!/usr/bin/env bash
# Purpose:    Check running services and offer to continue setup.
# Usage:      ./check-goethe-faust-stack.sh
# Inputs:     config.env (optional, for port overrides)
# Outputs:    Status report + interactive guided setup
# Dependencies: docker, curl; optionally claude (for MCP check)
# Assumptions: Run from the goethe-faust/ directory.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Load config for ports
QLEVER_PORT=7030
SHMARQL_PORT=7032
MCPO_PORT=8001
INDEX_NAME=goethe-faust
if [ -f config.env ]; then
  # shellcheck disable=SC1091
  set -a; source config.env; set +a
fi

GREEN='\033[0;32m'; RED='\033[0;31m'
YELLOW='\033[1;33m'; NC='\033[0m'

ok()   { echo -e "  ${GREEN}UP${NC}    $*"; }
down() { echo -e "  ${RED}DOWN${NC}  $*"; }
info() { echo -e "  ${YELLOW}INFO${NC}  $*"; }

check_http() { curl -sf "$1" -o /dev/null 2>/dev/null; }

# ---- Docker containers ----
echo "=== Docker containers ==="
docker ps --format '  {{.Names}}  {{.Status}}  {{.Ports}}' \
  | grep -E 'qlever|shmarql|mcpo' || echo "  (none matching)"
echo ""

# ---- Endpoint health ----
echo "=== Endpoint health ==="

QLEVER_UP=0; SHMARQL_UP=0; MCPO_UP=0; MCP_CLAUDE_UP=0

if check_http "http://localhost:${QLEVER_PORT}/?cmd=stats"; then
  ok "QLever   http://localhost:${QLEVER_PORT}"; QLEVER_UP=1
else
  down "QLever   http://localhost:${QLEVER_PORT}"
fi

if check_http "http://localhost:${SHMARQL_PORT}/"; then
  ok "SHMARQL  http://localhost:${SHMARQL_PORT}"; SHMARQL_UP=1
else
  down "SHMARQL  http://localhost:${SHMARQL_PORT}"
fi

if check_http "http://localhost:${MCPO_PORT}/openapi.json"; then
  ok "MCPO     http://localhost:${MCPO_PORT}"; MCPO_UP=1
else
  down "MCPO     http://localhost:${MCPO_PORT}"
fi

if command -v claude &>/dev/null; then
  if claude mcp list 2>/dev/null | grep -q "$INDEX_NAME"; then
    ok "MCP→Claude  registered as '$INDEX_NAME'"; MCP_CLAUDE_UP=1
  else
    down "MCP→Claude  not registered"
  fi
else
  info "MCP→Claude  'claude' not in PATH — skipping"
fi

echo ""

# ---- Guided next steps ----

if [ "$QLEVER_UP" -eq 0 ]; then
  echo "QLever is not running. Start the stack first:"
  echo ""
  echo "  ./setup.sh up"
  exit 0
fi

OFFERED=0

# Option 1: register MCP with Claude Code
if [ "$MCP_CLAUDE_UP" -eq 0 ] && command -v claude &>/dev/null; then
  echo "QLever is up but not registered with Claude Code."
  printf "  Register MCP server now? [y/N] "
  read -r ans
  if [[ "$ans" =~ ^[Yy]$ ]]; then
    ./setup.sh mcp-add
    OFFERED=1
  fi
fi

# Option 2: start MCPO for OpenWebUI
if [ "$MCPO_UP" -eq 0 ]; then
  echo "MCPO is not running (needed for OpenWebUI browser chat)."
  printf "  Start MCPO now? [y/N] "
  read -r ans
  if [[ "$ans" =~ ^[Yy]$ ]]; then
    ENV_FILE_FLAG=""
    [ -f .env.runtime ] && ENV_FILE_FLAG="--env-file .env.runtime"
    # shellcheck disable=SC2086
    docker compose -f docker-compose.qlever.yml $ENV_FILE_FLAG \
      up -d mcpo
    echo "  MCPO started."
    MCPO_UP=1
    OFFERED=1
  fi
fi

# Print OpenWebUI tools URL if MCPO is up
if [ "$MCPO_UP" -eq 1 ]; then
  LOCAL_IP="$(hostname -I 2>/dev/null | awk '{print $1}' \
    || ipconfig getifaddr en0 2>/dev/null \
    || echo 'THIS_SERVER_IP')"
  echo ""
  echo "=== OpenWebUI Tools URL ==="
  echo "  OpenWebUI → Admin → Settings → Tools:"
  echo ""
  echo "    http://${LOCAL_IP}:${MCPO_PORT}"
  echo ""
fi

if [ "$OFFERED" -eq 0 ]; then
  echo "All services nominal. Nothing to do."
fi
