#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== SmartWork AI Initialization ==="
echo ""

echo "1. Running database migrations (backend)"
cd "$ROOT_DIR/backend" && alembic upgrade head 2>/dev/null || echo "Note: alembic upgrade head skipped (no running DB)"

echo ""
echo "2. Seeding default plans and running tests"
cd "$ROOT_DIR/backend" && python -m pytest -q --seed-disabled 2>/dev/null || python -m pytest -q

echo ""
echo "=== Initialization complete ==="