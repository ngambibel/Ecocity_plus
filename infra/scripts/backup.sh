#!/usr/bin/env bash
# Sauvegarde PostgreSQL d'EcoCity (dump logique compressé + rétention).
#
# Bar minimal « sauvegardes testées » de l'Étape 6 : un dump nightly, restaurable
# (voir restore.sh). Pour la reprise à un instant T (PITR), passer à pgBackRest ou
# WAL-G en archivant les WAL — voir infra/DEPLOIEMENT.md.
#
# Usage (depuis la racine du dépôt, pile prod lancée) :
#   bash infra/scripts/backup.sh
# Variables : COMPOSE_FILE, SERVICE_PG, PG_USER, PG_DB, BACKUP_DIR, RETENTION_JOURS.
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-infra/docker-compose.prod.yml}"
SERVICE_PG="${SERVICE_PG:-postgres}"
PG_USER="${POSTGRES_USER:-ecocity}"
PG_DB="${POSTGRES_DB:-ecocity}"
BACKUP_DIR="${BACKUP_DIR:-infra/backups}"
RETENTION_JOURS="${RETENTION_JOURS:-14}"

horodatage="$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"
fichier="$BACKUP_DIR/ecocity-$horodatage.sql.gz"

echo "→ Sauvegarde de $PG_DB vers $fichier"
# pg_dump en format texte, compressé. (--clean --if-exists rend le dump rejouable.)
docker compose -f "$COMPOSE_FILE" exec -T "$SERVICE_PG" \
  pg_dump -U "$PG_USER" --clean --if-exists "$PG_DB" | gzip > "$fichier"

taille="$(du -h "$fichier" | cut -f1)"
echo "✓ Sauvegarde terminée ($taille)."

# Rétention : supprime les dumps plus vieux que RETENTION_JOURS.
find "$BACKUP_DIR" -name 'ecocity-*.sql.gz' -mtime "+$RETENTION_JOURS" -print -delete || true
echo "✓ Rétention appliquée (> $RETENTION_JOURS jours supprimés)."
