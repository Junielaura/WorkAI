#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ $# -ne 1 ]]; then
  echo "Usage : $0 backups/<timestamp>" >&2
  exit 1
fi

BACKUP_DIR="$1"
if [[ ! -f "$BACKUP_DIR/database.dump" ]]; then
  echo "Dump introuvable : $BACKUP_DIR/database.dump" >&2
  exit 1
fi

read -r -p "Cette opération écrase la base applicative. Continuer ? [oui/NON] " answer
if [[ "$answer" != "oui" ]]; then
  echo "Restauration annulée."
  exit 1
fi

if [[ -f "$BACKUP_DIR/SHA256SUMS" ]]; then
  (cd "$BACKUP_DIR" && sha256sum -c SHA256SUMS)
fi

echo "Arrêt de l'API et du worker"
docker compose stop backend worker

echo "Restauration PostgreSQL"
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < "$BACKUP_DIR/database.dump"

echo "Restauration du stockage"
WORK_DIR="$(mktemp -d)"
tar -xzf "$BACKUP_DIR/storage.tar.gz" -C "$WORK_DIR"
docker compose cp "$WORK_DIR/storage" backend:/data/
rm -rf "$WORK_DIR"

echo "Application des migrations"
docker compose run --rm backend alembic upgrade head

echo "Redémarrage"
docker compose start backend worker

echo "Restauration terminée."
