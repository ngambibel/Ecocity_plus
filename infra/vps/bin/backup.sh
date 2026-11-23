#!/bin/bash
# Sauvegarde nocturne : base (format custom) + medias, controle d'integrite, retention 14 jours.
set -euo pipefail; umask 077
B=/var/backups/ecocity; mkdir -p $B; T=$(date +%Y%m%d-%H%M%S); cd /opt/ecocity/deploy
docker compose exec -T postgres pg_dump -U postgres -Fc ecocity >$B/db-$T.dump.part
docker compose exec -T postgres pg_restore -l <$B/db-$T.dump.part >/dev/null
mv $B/db-$T.dump.part $B/db-$T.dump
docker run --rm -v ecocity_media:/m:ro --entrypoint tar redis:7-alpine -C /m -czf - . >$B/media-$T.tgz
find $B -type f -mtime +14 -delete
echo "OK $T $(du -h $B/db-$T.dump | cut -f1)"
