#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <profix-db.dump> <profix-uploads.tar.gz>" >&2
  exit 2
fi
DB_FILE="$(realpath "$1")"
UPLOAD_FILE="$(realpath "$2")"
[[ -s "$DB_FILE" && -s "$UPLOAD_FILE" ]] || { echo "Fichier de sauvegarde absent ou vide." >&2; exit 2; }

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
echo "ATTENTION : cette opération remplace les données de la base et les fichiers joints de l'environnement courant."
read -r -p 'Tapez RESTAURER pour confirmer : ' CONFIRM
[[ "$CONFIRM" == "RESTAURER" ]] || { echo "Restauration annulée."; exit 1; }

# Stop application writes while the database and private file volume are restored.
docker compose stop frontend backend || true
docker compose up -d db

docker compose exec -T db sh -c 'pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$DB_FILE"

docker compose run --rm --no-deps --entrypoint sh backend -c 'find /data/uploads -mindepth 1 -maxdepth 1 -exec rm -rf {} +; tar xzf - -C /data/uploads' < "$UPLOAD_FILE"
docker compose up -d backend frontend

echo "Restauration terminée. Contrôlez /health/ready et les parcours essentiels avant de rouvrir le service."
