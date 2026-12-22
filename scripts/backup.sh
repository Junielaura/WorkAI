#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="${1:-backups/$STAMP}"
mkdir -p "$OUT_DIR"

echo "Sauvegarde PostgreSQL vers $OUT_DIR/database.dump"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$OUT_DIR/database.dump"

echo "Sauvegarde du stockage"
docker compose exec backend mkdir -p /data/storage
docker compose cp backend:/data/storage "$OUT_DIR/storage"
tar -czf "$OUT_DIR/storage.tar.gz" -C "$OUT_DIR" storage
rm -rf "$OUT_DIR/storage"

(cd "$OUT_DIR" && sha256sum database.dump storage.tar.gz > SHA256SUMS)

echo "Sauvegarde terminée : $OUT_DIR"
echo "Restauration : ./scripts/restore.sh $OUT_DIR"
