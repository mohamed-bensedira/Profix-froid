#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$ROOT_DIR/backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"

DB_FILE="$BACKUP_DIR/profix-db-$STAMP.dump"
UPLOAD_FILE="$BACKUP_DIR/profix-uploads-$STAMP.tar.gz"

cd "$ROOT_DIR"
docker compose exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$DB_FILE"
docker compose exec -T backend sh -c 'tar czf - -C /data/uploads .' > "$UPLOAD_FILE"

chmod 600 "$DB_FILE" "$UPLOAD_FILE"
sha256sum "$DB_FILE" "$UPLOAD_FILE" > "$BACKUP_DIR/profix-$STAMP.sha256"
printf 'Sauvegarde terminée :\n- %s\n- %s\n' "$DB_FILE" "$UPLOAD_FILE"
printf 'Conservez ces fichiers hors du serveur et testez régulièrement leur restauration.\n'
