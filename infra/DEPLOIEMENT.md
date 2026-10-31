# Déploiement & sauvegardes — EcoCity (Étape 6, pilote)

Préproduction puis **production minimale** sur une machine (plan §1 : 4 vCPU / 8 Go), avec
des **sauvegardes testées**. Tant que le pilote n'est pas franchi, aucun argent réel : CamPay
reste en démo (Étape 7).

## 1. Préparer la machine
- Docker + Docker Compose v2, un domaine pointant vers l'IP (ex. `pilote.ecocity.cm`), ports 80/443 ouverts.
- Cloner le dépôt, puis `cp .env.prod.example .env.prod` et **renseigner** : `DJANGO_SECRET_KEY`
  (clé forte), `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `SITE_ADDRESS`,
  `POSTGRES_PASSWORD` (+ `DATABASE_URL` cohérent), identifiants MinIO.

## 2. Lancer la pile
```bash
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod up -d --build
```
`web` exécute automatiquement `collectstatic` + `migrate` au démarrage, puis `gunicorn`.
Caddy obtient le certificat TLS (Let's Encrypt) pour `SITE_ADDRESS`.

Créer un administrateur puis (préprod) peupler le pilote :
```bash
docker compose -f infra/docker-compose.prod.yml exec web python manage.py createsuperuser
docker compose -f infra/docker-compose.prod.yml exec web python manage.py seed_pilote   # préprod only
```
> `seed_pilote` est une **simulation de démonstration** (zone dense + 4 semaines de collecte).
> En production réelle, on enrôle la vraie zone, on colle les QR, et on encaisse les espèces
> depuis l'écran **/paiements/**.

## 3. Sauvegardes (testées)
Dump logique compressé + rétention :
```bash
bash infra/scripts/backup.sh            # -> infra/backups/ecocity-AAAAMMJJ-HHMMSS.sql.gz
```
Planifier chaque nuit (cron hôte) :
```
15 1 * * *  cd /opt/ecocity && bash infra/scripts/backup.sh >> infra/backups/cron.log 2>&1
```
**Tester la restauration** (obligatoire avant d'ouvrir le pilote) :
```bash
bash infra/scripts/restore.sh infra/backups/ecocity-AAAAMMJJ-HHMMSS.sql.gz
```
Vérifier ensuite que `/pilote/` et `/tournees/` répondent et que les compteurs sont cohérents.

> **PITR (reprise à l'instant T)** : le dump nightly borne la perte à 24 h. Pour descendre à
> quelques minutes, archiver les WAL avec **pgBackRest** ou **WAL-G** (stockage objet),
> `archive_mode=on` côté PostgreSQL ; évolution prévue après la porte du pilote.

## 4. Mises à jour
```bash
git pull
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod up -d --build web worker-critique worker-lourd beat
```
`migrate` tourne au démarrage de `web`. Faire une **sauvegarde avant** toute migration.

## 5. Rollback
1. `git checkout <tag/commit précédent>` puis rebuild (`up -d --build`).
2. Si une migration doit être défaite : restaurer le dump pris avant la mise à jour (§3).

## 6. Porte de sortie du pilote
Suivre `/pilote/` chaque semaine : **N foyers/jour** mesuré, **taux de réalisation ≥ 98 %**,
**aucune perte de passage hors ligne** (file de synchro vidée côté app Personnel). Tant que la
porte n'est pas franchie, on corrige avant d'enchaîner sur l'Étape 7 (argent réel).
