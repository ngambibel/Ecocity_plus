#!/usr/bin/env bash
# Restauration d'une sauvegarde EcoCity (voir backup.sh).
#
# Usage :  bash infra/scripts/restore.sh infra/backups/ecocity-AAAAMMJJ-HHMMSS.sql.gz
# ATTENTION : écrase le contenu de la base cible (dump généré avec --clean).
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-infra/docker-compose.prod.yml}"
SERVICE_PG="${SERVICE_PG:-postgres}"
PG_USER="${POSTGRES_USER:-ecocity}"
PG_DB="${POSTGRES_DB:-ecocity}"

fichier="${1:-}"
if [[ -z "$fichier" || ! -f "$fichier" ]]; then
  echo "Usage : $0 <chemin-dump.sql.gz>" >&2
  exit 1
fi

echo "→ Restauration de $fichier dans $PG_DB (écrase les données)."
gunzip -c "$fichier" | docker compose -f "$COMPOSE_FILE" exec -T "$SERVICE_PG" \
  psql -U "$PG_USER" -d "$PG_DB"
echo "✓ Restauration terminée."
