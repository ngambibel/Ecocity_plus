# Déploiement & sauvegardes — EcoCity (Étape 6, pilote)

> ⛔ **Procédure non utilisée sur le VPS de production.** Voir [CAHIER_DE_BORD.md](../CAHIER_DE_BORD.md).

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

## 6bis. Production réelle sur un VPS (Ubuntu/Debian, CamPay réel)

Déploiement complet avec **argent réel** (profil `config.settings.prod`). Prérequis : un VPS
≈ 4 vCPU / 8 Go, un **domaine** pointant vers l'IP, et un **compte CamPay** (identifiants API).

### a. Installer Docker (une fois)
```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER && newgrp docker   # pour lancer docker sans sudo
docker --version && docker compose version
```

### b. DNS
Créer un enregistrement **A** `ecocity.cm` (et `www`) → IP du VPS. Ouvrir les ports **80** et
**443** (`ufw allow 80,443/tcp`). Attendre la propagation (Caddy a besoin du domaine pour le TLS).

### c. Récupérer le code et configurer
```bash
sudo mkdir -p /opt/ecocity && sudo chown $USER /opt/ecocity
git clone https://github.com/ngambibel/Ecocity_plus.git /opt/ecocity
cd /opt/ecocity
cp .env.prod.example .env.prod
nano .env.prod   # renseigner TOUTES les valeurs « CHANGER-… »
```
À renseigner impérativement : `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`,
`DJANGO_CSRF_TRUSTED_ORIGINS`, `SITE_ADDRESS`, `POSTGRES_PASSWORD` (+ `DATABASE_URL` cohérent),
identifiants **MinIO**, **CamPay** (`CAMPAY_BASE_URL=https://www.campay.net/api`, username,
password, webhook key), **e-mail** SMTP, et **FCM** (push) si les apps l'utilisent.

### d. Lancer la pile
```bash
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod up -d --build
docker compose -f infra/docker-compose.prod.yml logs -f web   # suivre collectstatic + migrate + gunicorn
```
`web` exécute `collectstatic` + `migrate` au démarrage. Caddy obtient le certificat Let's Encrypt
pour `SITE_ADDRESS`. Les **migrations multi-ville** (Étape 10) créent une ville par défaut *Douala*.

### e. Créer le premier gérant (écran de connexion, Étape 10)
Le back-office exige une **connexion** ; seuls **administrateur / superviseur** y accèdent.
```bash
cd /opt/ecocity
docker compose -f infra/docker-compose.prod.yml exec web python manage.py createsuperuser
```
Puis, dans l'**admin Django** `https://ecocity.cm/admin/` : créer les **villes** réelles,
et pour chaque ville un **superviseur**/agent/collecteur rattaché (champ « ville »). Un gérant
sans ville (administrateur) voit toutes les villes ; un superviseur ne voit que la sienne.

### f. Brancher le webhook CamPay
Dans le tableau de bord CamPay, pointer le webhook vers :
```
https://ecocity.cm/api/v1/paiements/webhook/campay/
```
(Ce chemin `/api/` n'exige pas de session : il reste accessible à CamPay.)

### g. Vérifier
```bash
curl -I https://ecocity.cm/                       # 302 -> /connexion/ (TLS valide)
curl -I https://ecocity.cm/api/schema/            # 200
```
Se connecter sur `https://ecocity.cm/connexion/`, vérifier le tableau de bord, enrôler un
domicile (QR + PDF), encaisser un paiement test.

### h. Apps mobiles
Dans `mobile-client/.env` et `mobile-personnel/.env`, mettre `API_BASE_URL=https://ecocity.cm`,
puis rebâtir (`npm run build` + `npx cap sync android`) et distribuer les APK.

### i. Sauvegardes automatiques
Voir §3 : planifier `infra/scripts/backup.sh` en cron nocturne et **tester la restauration**
avant l'ouverture au public.

## 6. Porte de sortie du pilote
Suivre `/pilote/` chaque semaine : **N foyers/jour** mesuré, **taux de réalisation ≥ 98 %**,
**aucune perte de passage hors ligne** (file de synchro vidée côté app Personnel). Tant que la
porte n'est pas franchie, on corrige avant d'enchaîner sur l'Étape 7 (argent réel).
