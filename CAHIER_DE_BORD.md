# 📕 CAHIER DE BORD — EcoCity (production)

> ## ⛔ LECTURE OBLIGATOIRE
> **Aucun développeur (humain ou IA) ne modifie le code, le serveur ou les données avant d'avoir lu ce cahier en entier.**
> Après chaque intervention : **mettre à jour** l'état (§2), les tâches (§8) et le journal (§10), dans le même commit.
>
> **Aucun secret ici** : ni mot de passe, ni token, ni clé, ni contenu de `.env*`.
> Construction fonctionnelle de l'application : voir `CAHIER_DE_CONSTRUCTION.md`.

Dernière mise à jour : **2026-12-01** (**correctif CI** : le job `backend` de GitHub Actions échouait sur `pip install .[dev]` — setuptools récent refuse la découverte « flat-layout » ; ajout de `[build-system]` + `[tool.setuptools.packages.find]` dans `backend/pyproject.toml`. Aucun effet sur la prod, aucune migration) · app client **re-skinnée au design « Ember Grid »** · **une seule commande de gaz ouverte par domicile** · renouvellement : **barre d'onglets en icônes seules**, **numéro Mobile Money à débiter saisissable** (défaut = numéro du compte), **logos MTN MoMo / Orange Money**)

---

## 1. Règles impératives

1. **Ne jamais déployer un code qui ne contient pas les correctifs du §4.2** : cela réintroduirait des failles graves.
2. **Ne pas désactiver la connexion SSH par mot de passe.** Choix explicite du propriétaire. On protège autrement (fail2ban, pare-feu).
3. **Ne pas suivre `infra/DEPLOIEMENT.md` ni `infra/docker-compose.prod.yml`** sur ce VPS : la production utilise `/opt/ecocity/deploy`.
4. **Sauvegarder avant toute migration** ; ne déployer que si tous les tests passent.
5. **Jamais de simulateur de paiement, de SMS ou de code en production** (faux crédits, codes dans les journaux).
6. **Jamais de secret** dans Git, un message, un ticket ou une capture.
7. **PgBouncer est en mode transaction** : pas de `LISTEN/NOTIFY`, verrou consultatif de session, `SET` de session ni curseur serveur.
8. **Pas d'appel réseau à un fournisseur de paiement dans une transaction** de base de données.
9. **Ne pas publier de port** PostgreSQL, PgBouncer ou Redis : Docker contourne le pare-feu UFW.
10. **Ne pas toucher aux enregistrements MX/TXT** du domaine (e-mails Private Email).
11. **Chaque correctif de sécurité garde son test** dans `backend/tests/`.

## 2. État actuel

| Élément | État au 2026-11-24 |
|---|---|
| https://ecocity.city | ✅ En ligne, **pas ouvert au public**. **Racine `/` = interface client** (SPA Ionic/React servi par Nginx) ; back-office gérant sous **`/gestion/`** ; `/admin/` inchangé |
| Interface client = **PWA installable** | ✅ Installable (Android/Chrome/Edge/Windows via l'invite ; iOS via « Sur l'écran d'accueil ») : manifeste + service worker (Workbox). **Hors ligne** : app précachée, API client en *NetworkFirst*, tuiles en *CacheFirst*. **Scan QR web** (ZXing). **Push web** : code FCM prêt, **inactif tant que la config Firebase Web n'est pas fournie** (§8) |
| **App client — design « Ember Grid »** | ✅ **Déployé le 2026-11-30** (PWA rebâtie `--env-file .env.pwa` + bascule atomique de `/var/www/ecocity-client`). L'app client (Ionic/React) a été **re-skinnée d'après les maquettes `EcoCity_App_Client/`** : design system porté (`src/theme/ds-core.css` = `eco.css`, `ds-client.css`, `ds-fonts.css` JetBrains Mono, `ds-app.css`) ; **barre d'onglets flottante** (Accueil · Programme · **Scanner central en relief** · Paiements · Profil) via `useIonRouter` (direction `root`) à la place d'`IonTabs` ; coquille partagée `EcranClient` (en-tête emblème + salutation + avatar) ; écrans Accueil/Programme/Paiements/Profil/Scanner réécrits en liant aux **vraies données** (aucune donnée inventée : jours restants calculés depuis `abonnement_fin`, prochaine collecte via `programmeDomicile`). **Interface livreur inchangée** (hors maquettes). **Reste : passage visuel sur téléphone** (je n'ai pas pu screenshoter l'app connectée en session) |
| Base de données | 1 compte : l'administrateur. ⚠️ Mot de passe provisoire à changer, 2FA à activer |
| Tests | ✅ 311 réussis (backend), ruff OK, migrations cohérentes ; **compilation front non refaite** (node absent du VPS → machine du développeur) |
| Code déployé | `main` **locale au VPS** ; à pousser sur GitHub par le propriétaire (§7) |
| Mobile Money (CamPay) | 🟡 **Production, actif** : authentification validée ; aucun paiement réel ni webhook testé. ⚠️ Argent réel |
| Envoi du code de vérification | ⏸️ **En pause.** WhatsApp codé mais inactif ; Orange Cameroun prévu. Protection des comptes **maintenue** ; secours : code généré dans `/admin/` |
| Push (FCM) | 🟡 Authentification validée ; aucun envoi réel. Natif : apps à recompiler avec `google-services.json`. **Web (PWA)** : ✅ **activé** le 2026-11-28 (config Firebase Web `ecocity-ad2d0` + clé VAPID, dans `/opt/ecocity/deploy/.env.pwa`, hors Git) — jeton FCM web `plateforme="web"`, **zéro changement backend**. Reste : **tester un envoi réel** vers un navigateur abonné |
| **Notif. commande gaz** | ✅ **Déployé** le 2026-11-29. À chaque commande entrant dans la file « à livrer » (espèces à la création ; prépayée à la confirmation du paiement), le personnel de la **ville du client** — **gérants + agents + livreurs** — reçoit un **push + e-mail** (`notifier`, événement `commande_gaz`) et le gérant une **cloche** back-office. Tâche Celery `notifier_commande_gaz` après commit. Cloisonné ville |
| **Rappels réabonnement** | ✅ **Déployé** le 2026-11-29. Rappel **chaque jour pendant les 7 derniers jours** (J-7…J-1, puis J0) au lieu de J-5/J-2/J0 (`relances.py`, `TypeRelance` J7…J1, gabarits seedés). **Relais local PWA** : notifications **sonores** (vibreur, son système) déclenchées **hors ligne** par **Periodic Background Sync** + repli à l'ouverture (`public/rappels-sw.js` importé dans le SW Workbox ; échéances lues dans un cache alimenté par `src/native/rappels.ts`). Limite : la synchro périodique est Chromium + PWA installée ; iOS ⇒ repli à l'ouverture seulement |
| **Finances par ville & retraits** | ✅ **Déployé** le 2026-11-29 (solde CamPay global **réservé aux admins** depuis le 2026-11-29 soir). Écran `/gestion/finances/` : **registre interne par ville** (encaissé Mobile Money confirmé − retraits engagés = montant retirable) + **solde CamPay réel global** (référence). **Retrait** = décaissement Mobile Money vers un **numéro saisi par le gérant**, protégé par **code Google Authenticator (TOTP)** ; **3 échecs → blocage 1 h**. Nouveau port `solde()`/`decaisser()` (CamPay + simulateur), modèle `paiements.Retrait`. ⚠️ **Argent réel sortant** : décaissement CamPay **jamais testé** ; dépend de l'activation du décaissement sur le compte CamPay (comme la collecte) |
| Fond de carte | ✅ **Auto-hébergé** : tileserver-gl + `cameroun.mbtiles` (OpenMapTiles), servi par Nginx sous `/tiles/`. Remplace le serveur public OSM (accès bloqué). Apps mobiles **à recompiler** pour la nouvelle URL |
| E-mail / Sentry | ⛔ Non configurés |
| SMS | ⛔ Volontairement désactivés |
| Sauvegardes | ✅ Locales, chaque nuit, et sauvegardes régulières du **fournisseur VPS** (payées par le propriétaire ; fréquence et restauration **non vérifiées**) |
| Redémarrage du VPS | ⛔ En attente (mises à jour), jamais testé |
| **Livraison de gaz** | ✅ **Déployée** le 2026-11-29. Nouveau rôle `livreur` ; app `apps.gaz` (dépôts partenaires, stock, commandes). **Révisé 2026-11-29 (soir)** : **toute** commande se paie **à la livraison (espèces)** — plus de prépaiement Mobile Money ; abonnement de collecte actif exigé ; **échange bouteille vide↔pleine** (la 1re livraison **fournit** la bouteille, les suivantes sont un échange) ; **frais de livraison** par dépôt, ajoutés au prix du gaz ; **1re livraison aux frais offerts** pour les clients ayant payé l'abonnement **à l'avance** (l'agent coche « payé à l'avance » à l'enrôlement → encaisse l'abonnement + accorde l'offre). Back-office gérant sous `/gestion/gaz/`. Interface **livreur intégrée à la PWA client**. **MAJ 2026-11-30 : une seule commande ouverte par domicile** — `creer_commande` refuse (`ErreurConflit` → 409) une 2e commande tant qu'une commande du domicile est `en_attente_paiement`/`a_livrer`/`en_cours` (sérialisé par le verrou de ligne domicile existant) ; le front désactive le bouton « Commander » (passe « Commande en cours ») via `domicile_id` ajouté au résumé de commande |

## 3. Infrastructure

- **VPS** : Ubuntu 24.04, 8 vCPU, 23 Go RAM, 300 Go, swap 4 Go. IP `161.97.182.101`.
- **Domaine** : `ecocity.city` (Namecheap). `@`, `www`, `api` → IP du VPS. Pas d'IPv6 (AAAA).
- **HTTPS** : Let's Encrypt, renouvellement automatique (simulation réussie).

```
Internet → Nginx (hôte, 80/443, TLS, limites de débit)
             → `/` + routes SPA : interface client statique (/var/www/ecocity-client)
             → tileserver-gl (127.0.0.1:8080) : fond de carte /tiles/ (proxy + cache Nginx)
             → `/gestion/`, `/admin/`, `/api/`, `/static/` → web : gunicorn 8 processus × 12 threads (127.0.0.1:8000)
                 → PgBouncer (12 000 clients max) → PostgreSQL 16 + PostGIS
                 → redis        (broker Celery, persistant, noeviction)
                 → redis-cache  (cache, verrous, codes ; LRU)
Celery : worker-critique, worker-lourd, beat
```

| Emplacement | Contenu |
|---|---|
| `/opt/ecocity/app` | Clone du dépôt. **Sans accès à GitHub** (clé retirée par le propriétaire) : échanges par bundle (§7) |
| `/opt/ecocity/deploy` | Docker Compose, Dockerfile, surcouche, scripts. Copie de référence **sans secret** dans `infra/vps` ; secrets non sauvegardés (§8) |
| `deploy/overlay/vps.py` | Réglages Django de production (complète `config.settings.prod`) |
| `deploy/overlay/verrou.py` | Anti-force brute : 8 échecs par téléphone+IP, 50 par téléphone, sur 15 min |
| `deploy/overlay/*_indisponible.py` | Refus propre tant que CamPay / SMS ne sont pas configurés |
| `deploy/.env.app`, `.env.db`, `.env.migrate` | **Secrets** (root, mode 600) |
| `deploy/requirements.lock` | Versions Python figées |
| `/etc/nginx/sites-available/ecocity`, `/etc/nginx/conf.d/ecocity-limits.conf`, `/etc/nginx/snippets/ecocity-*` | Nginx |
| `/var/www/ecocity-client` | **Interface client web** : build statique du SPA `mobile-client` (Vite). Servi par Nginx à la racine `/` avec repli SPA. **Non versionné** (régénéré, voir §5 « Reconstruire le front client ») |
| `/etc/sysctl.d/90-ecocity.conf`, `/etc/fail2ban/jail.d/sshd.local` | Noyau, fail2ban |
| `/var/backups/ecocity` | Sauvegardes (14 jours) |
| Volume Docker `ecocity_media` | Photos et exports. **MinIO n'est pas utilisé** |
| `/opt/ecocity/deploy/tiles` | Fond de carte auto-hébergé : `serve/cameroun.mbtiles` (servi), `data/` + `planetiler.jar` (build). **Non versionné** (volumineux). Procédure : `infra/vps/tiles/README.md` |

Décisions à connaître :
- **PgBouncer** plutôt que `max_connections=10000` : PostgreSQL crée un processus par connexion.
- **`CONN_MAX_AGE=300`** vers PgBouncer : l'ouverture d'une connexion (SCRAM) est coûteuse ; 48 → 123 req/s mesurés.
- **Rôle SQL `ecocity` non superutilisateur** : les extensions (`postgis`, `btree_gist`) sont créées par `deploy/initdb`.
- **HSTS sans `includeSubDomains` ni `preload`** : quasi irréversibles.
- **Limites Nginx larges** : les abonnés mobiles partagent souvent une même IP (CGNAT).
- **`X-Forwarded-For` est écrasé par Nginx** : ne pas ajouter de proxy ou CDN sans revoir `NUM_PROXIES`, `verrou.py` et `adresse_ip()`.

## 4. Ce qui a été fait

### 4.1 Serveur (2026-11-23)
Pare-feu (22, 80, 443), fail2ban, swap, réglages noyau, Docker, Nginx, certificat, sauvegarde nocturne (01:15) avec restauration de la **base** testée (63 tables sur 63).

### 4.2 Audit et correctifs (2026-11-23, déployés)

| # | Problème | Correctif |
|---|---|---|
| 1 | **Vol de compte** : téléphone non vérifié à l'inscription | `telephone_verifie` ; aucune donnée client sans code ; reprise du numéro par le titulaire ; jetons révoqués (`CHECK_REVOKE_TOKEN`) — `comptes/verification.py` |
| 2 | **Photos** : data URL dans un champ de 255 caractères | Décodage, réencodage JPEG sans EXIF, stockage fichier — `collectes/photos.py` ; affichage cloisonné par ville |
| 3 | **Tournées** : un collecteur pouvait clôturer celle d'un autre | Prise et clôture réservées au collecteur concerné |
| 4 | **Paiements** : appel CamPay dans une transaction | Trace validée avant l'appel ; `PaiementRefuse` / `PaiementIncertain` ; récupération par webhook avec contrôle de référence ; anti-doublon 15 min — `paiements/services.py` |
| 5 | **QR / 2FA** : désactivation d'un QR d'une autre ville ; 2FA non appliquée | Cloisonnement ; TOTP obligatoire (`EXIGER_2FA`) pour back-office et `/admin/` |
| 6 | **Dépendances** : `packaging` absent (Celery plantait) ; migration sans `btree_gist` | Déclarées |

### 4.3 Vérification du téléphone par WhatsApp (2026-11-24, déployée, inactive)
- Choix du propriétaire : **WhatsApp Cloud API (Meta)**, API `v26.0`, modèle `ecocity_code` (fr, catégorie *authentication*).
- Code : `integrations/adaptateurs/whatsapp.py`, port `PasserelleCode`, nom logique `code`.
- Limites : code 10 min, 5 essais, 20 essais/jour, 3 envois/h par compte, `CODES_MAX_JOUR` = 1000 au total.
- Écran : `mobile-client/src/components/VerifierTelephone.tsx`.
- Secours : `/admin/` → Utilisateurs → « Générer un code de vérification » (24 h). **Donner ce code uniquement en appelant ce numéro ou en personne.**
- Un envoi accepté par Meta ne prouve pas la remise (numéro sans WhatsApp).

### 4.4 Mesures de charge (2026-11-23, **avant** les correctifs, base presque vide, depuis le VPS)

| Test | Résultat |
|---|---|
| 10 000 connexions PgBouncer | 0 erreur, 40 connexions PostgreSQL réelles |
| 10 000 connexions sur chaque Redis | 0 erreur |
| 10 000 connexions HTTPS, 1 requête chacune | 10 000 × 200 ; médiane 8,4 s, p95 14,2 s |
| API avec base, 100 clients | 123 req/s, p95 2,2 s |

➡️ Le VPS **tient 10 000 connexions, pas 10 000 requêtes rapides simultanées**.

## 5. Procédures

Toutes depuis `/opt/ecocity/deploy`, sauf mention contraire.

**Voir l'état / les journaux**
```bash
docker compose ps
docker compose logs --since 10m web worker-critique worker-lourd beat
```

**Tester** (base jetable ; n'utilise pas la production)
```bash
docker build -t ecocity-test --build-context src=../app/backend .
MM="--check --dry-run" bin/test.sh     # attendu : « N passed », « All checks passed! », « No changes detected »
```

**Déployer** — le bundle `/root/ecocity.bundle` vient de l'ordinateur du développeur (§7)
```bash
cd /opt/ecocity/app && git status && git checkout main && git fetch /root/ecocity.bundle main && git merge --ff-only FETCH_HEAD
cd /opt/ecocity/deploy          # puis lancer les tests ci-dessus
systemctl start ecocity-backup && journalctl -u ecocity-backup -n 5
docker tag ecocity-app:latest ecocity-app:precedente
docker compose build migrate && docker compose up -d
docker compose ps && curl -I https://ecocity.city/gestion/connexion/ && curl -sI https://ecocity.city/ | head -1  # back-office + accueil client
```

**Changer un réglage** : `nano .env.app` puis `docker compose up -d`.

**Reconstruire la PWA client (interface web à la racine)** — node absent du VPS, on passe par un conteneur jetable. Toute la config de build (API same-origin + Firebase/VAPID pour le push) est dans **`/opt/ecocity/deploy/.env.pwa`** (hors Git, mode 600 ; modèle dans `mobile-client/.env.example`). Sans ces variables, la PWA marche sauf le push.
```bash
docker run --rm -v /opt/ecocity/app:/app -w /app/mobile-client \
  --env-file /opt/ecocity/deploy/.env.pwa \
  node:20-bookworm bash -lc "npm install --no-audit --no-fund && npm run build"
# bascule atomique (pas de fichiers périmés, pas de trou de service)
rm -rf /var/www/ecocity-client.new && cp -r /opt/ecocity/app/mobile-client/dist /var/www/ecocity-client.new
chmod -R a+rX /var/www/ecocity-client.new
rm -rf /var/www/ecocity-client.old; mv /var/www/ecocity-client /var/www/ecocity-client.old
mv /var/www/ecocity-client.new /var/www/ecocity-client
git checkout -- mobile-client/package-lock.json   # ne pas committer la dérive du lock
```
`npm run build` génère aussi `public/firebase-messaging-sw.js` (worker push, inactif si pas de config). Les **icônes** sont générées une fois (versionnées) : `node scripts/gen-icons.mjs` dans un conteneur avec `sharp`. Nginx sert déjà `sw.js`/`manifest`/`firebase-messaging-sw.js` en `no-cache` et `/assets/` en immuable ; recharger Nginx seulement si la config change. `dist/` et `node_modules/` sont gitignorés.

**Nouvelle dépendance Python** : l'ajouter à `pyproject.toml`, puis à `requirements.lock` avec une version exacte (sinon elle n'est pas figée).

**Revenir en arrière** : ⚠️ ne pas simplement relancer une ancienne image. La migration `comptes.0003` ajoute une colonne obligatoire que le code `ecocity-app:avant-correctifs` ignore (créations de comptes en échec), et les failles reviendraient. Préférer un correctif en avant ; sinon restaurer aussi la base.

**Sauvegarder / restaurer** : `systemctl start ecocity-backup`. Vérifier une restauration dans une base **temporaire** :
```bash
F=$(ls -t /var/backups/ecocity/db-*.dump | head -1)
docker compose exec -T postgres psql -U postgres -c 'create database restore_test'
docker compose exec -T postgres pg_restore -U postgres -d restore_test < "$F"
docker compose exec -T postgres psql -U postgres -c 'drop database restore_test'
```

**2FA perdue** : `docker compose exec web python manage.py reinitialiser_2fa +237XXXXXXXXX`

## 6. Pièges rencontrés

- **`packaging` manquant** : les tests passaient (pytest l'installe), mais Celery plantait. Toujours vérifier les workers après un déploiement.
- **`btree_gist`** : 213 tests en erreur sur une base neuve avant la déclaration de dépendance.
- **CORS** : les apps Capacitor appellent l'API depuis `https://localhost` ; l'origine doit rester dans `CORS_ALLOWED_ORIGINS`.
- **Commandes `seed_*`** : données de démonstration. Ne pas les lancer en production.
- **`requests` manquant** : `google-auth` en a besoin ; sans lui tous les push échouaient. Même famille que `packaging` (`tests/test_dependances.py`).

## 7. Échanges avec GitHub (sans clé sur le VPS)

Choix du propriétaire : dépôt **privé**, **aucune clé de déploiement** sur le VPS.
Commandes à lancer sur l'ordinateur du développeur, dans son dépôt.

**VPS → GitHub**
```bash
scp root@161.97.182.101:/root/ecocity-vps.bundle .
git checkout main && git pull
git fetch ./ecocity-vps.bundle main && git merge --ff-only FETCH_HEAD
git push origin main
```
Si `--ff-only` refuse, ne pas forcer : `main` a divergé, il faut fusionner et relancer les tests.

**GitHub → VPS** (avant un déploiement)
```bash
git checkout main && git pull
git bundle create ecocity.bundle main && scp ecocity.bundle root@161.97.182.101:/root/
```
Les anciens fichiers `/root/ecocity-*.patch` sont remplacés par le bundle : ne pas les appliquer.

## 8. Reste à faire

### 🔴 Avant l'ouverture au public
- [x] Pousser le bundle du VPS sur GitHub (§7) — **fait le 2026-11-30** : `main` synchronisé jusqu'à `b2d205f` sur `ngambibel/Ecocity_plus` (push HTTPS fast-forward, token propriétaire). ⚠️ **Révoquer le token** après usage ; il n'est écrit nulle part sur le VPS
- [x] Créer l'administrateur
- [ ] **Première connexion : activer la 2FA et changer le mot de passe provisoire** (`/admin/password_change/`) — *propriétaire*
- [ ] Redémarrer le VPS et vérifier que tout remonte — *propriétaire / développeur*
- [ ] Sauvegardes du fournisseur : vérifier fréquence, rétention et tester une restauration — *propriétaire*
- [ ] Sauvegarder les **secrets** de `/opt/ecocity/deploy` (chiffrés, hors du VPS) — *développeur*
- [ ] Tester la restauration des **photos** (seule la base l'a été) — *développeur*
- [ ] ⏸️ Vérification du téléphone par **Orange Cameroun** : attendre les informations du propriétaire, puis écrire l'adaptateur (port `code`), adapter le bouton de l'app Client et tester un envoi réel. **Ne pas désactiver `telephone_verifie`** — *propriétaire puis développeur*
- [ ] CamPay : déclarer le webhook `https://ecocity.city/api/v1/paiements/webhook/campay/` et tester un petit paiement réel **avec l'accord du propriétaire** — *propriétaire / développeur*
- [ ] SMTP (Private Email) — *propriétaire*
- [ ] Firebase : `google-services.json` dans chaque app Android, puis push réel sur téléphone — *développeur*
- [x] **Push web de la PWA** : app Web Firebase créée, config + clé VAPID fournies (`/opt/ecocity/deploy/.env.pwa`), PWA rebâtie et déployée le 2026-11-28. **Reste : tester un envoi réel** vers un navigateur abonné (ex. via la console Firebase → Cloud Messaging → « Envoyer un message test » avec un jeton, ou un envoi applicatif) — *développeur*
- [ ] Renouveler CamPay (mot de passe, clé webhook) et Firebase une fois le VPS prêt (demande du propriétaire) — *propriétaire*
- [ ] Recompiler les deux apps avec `VITE_API_BASE_URL=https://ecocity.city`, tester sur téléphone (photos, QR, GPS, hors ligne, code) — *développeur*
- [ ] Supervision et alertes (site, disque, RAM, workers, sauvegardes, paiements sans référence) — *développeur*

### 🟠 Ensuite
- [x] **Déployer les nouveautés 2026-11-30** (app client re-skinnée + 1 commande gaz à la fois) — **fait le 2026-11-30** : sauvegarde `db-20261130-225842.dump`, rollback `ecocity-app:precedente`, **aucune migration** (« No migrations to apply »), web healthy, workers sans erreur, PWA rebâtie (`--env-file .env.pwa`) et basculée ; fumée : `/` 200, `/gestion/connexion/` GET 200, `/api/v1/moi/gaz/commandes/` 401, tuile 200, SW `no-cache` + config Firebase présente. **Non poussé sur GitHub** (choix du propriétaire). **Reste : passage visuel sur téléphone**
- [x] **Déployer les nouveautés 2026-11-29** (notif. commande gaz, rappels 7 j + relais PWA, finances/retraits) — fait le 2026-11-29 : sauvegarde `db-20261129-192952.dump`, image `ecocity-app:precedente` (rollback), 5 migrations appliquées, web healthy, PWA rebâtie (`--env-file .env.pwa`) et basculée ; **poussé sur GitHub** `ngambibel/Ecocity_plus` (token fourni par le propriétaire, puis détruit)
- [ ] **Retrait CamPay — argent réel** : vérifier que le **décaissement** (`/withdraw/`, consultation `/balance/`) est **activé sur le compte CamPay**, puis tester un **petit retrait réel avec l'accord du propriétaire**. Tant que non validé : le registre par ville et le solde fonctionnent, un retrait part en `en_attente` et doit être rapproché. Pas de réconciliation automatique du statut de retrait pour l'instant (à ajouter si besoin) — *propriétaire / développeur*
- [ ] **Rappels locaux PWA** : vérifier sur un téléphone Android (PWA installée) que la **synchro périodique** se déclenche et que la notification est **sonore** ; sur iOS, seul le repli à l'ouverture s'applique (documenté) — *développeur*
- [ ] **Blocage de retrait (1 h)** stocké dans le cache **redis-cache (LRU)** : une éviction sous forte pression mémoire pourrait raccourcir le blocage. Si une garantie dure est exigée, persister le compteur/verrou en base — *développeur*
- [x] ~~Gaz — 1re commande Mobile Money~~ : **supprimé** le 2026-11-29 (toute commande de gaz = espèces à la livraison ; aucun prépaiement CamPay pour le gaz). Le code MM gaz (`initier_paiement_gaz_mobile`, `confirmer_commande_gaz`, branche `nature=gaz` de `crediter_paiement`) reste présent mais **inutilisé** (historique) — *développeur*
- [ ] **Gaz — carte du dépôt** : le gérant saisit la position du dépôt en latitude/longitude (pas encore de carte `/tiles/` dans l'écran). Ajouter un sélecteur cartographique comme `zones/nouvelle.html` si besoin — *développeur*
- [ ] **Gaz — créer les comptes livreurs** : via le back-office `/gestion/gaz/livreurs/nouveau/` (téléphone + mot de passe, cadré ville). Pas de 2FA (rôle terrain) — *propriétaire / développeur*
- [ ] Vérification des passages et incidents : seule la ville est contrôlée (pas l'affectation) ; le scan QR ne contrôle pas la ville — attention à ne pas perdre de passage hors ligne
- [ ] Paiement incertain sans webhook : écran de traitement (aujourd'hui : journal `worker-lourd` pendant 24 h)
- [ ] Webhook WhatsApp de statut pour détecter les codes non remis
- [ ] Nouveau test de charge après correctifs, avec données réalistes ; améliorer le débit
- [x] Versionner `/opt/ecocity/deploy` sans secrets → `infra/vps` (reporter toute modification)
- [ ] Remplacer ou corriger `infra/` (Compose et procédure obsolètes)

### 🟡 Améliorations
- [ ] `zones/nouvelle.html` : scripts chargés depuis unpkg sans contrôle d'intégrité → les héberger
- [ ] Content-Security-Policy
- [x] Tuiles de carte **auto-hébergées** (tileserver-gl + mbtiles Cameroun, servi sous `/tiles/`) : on n'utilise plus le serveur public OSM (qui bloquait l'accès). Voir `infra/vps/tiles/README.md`. **Reste** : recompiler les apps mobiles pour prendre la nouvelle URL (inclus dans l'item « Recompiler les deux apps » ci-dessus)
- [ ] Figer les images Docker par empreinte ; supprimer les images `avant-*` devenues inutiles
- [ ] Choisir un fournisseur SMS si les avis de suspension doivent partir
- [ ] IPv6 (AAAA) après test

## 9. Décisions du propriétaire

| Date | Décision |
|---|---|
| 2026-11-23 | PostgreSQL et Redis dimensionnés pour 10 000 connexions |
| 2026-11-23 | Conserver la connexion SSH par mot de passe |
| 2026-11-23 | Pas de données existantes à migrer |
| 2026-11-23 | Corriger les six points de l'audit |
| 2026-11-24 | Vérification du téléphone par WhatsApp |
| 2026-11-24 | Sauvegardes externes assurées par le fournisseur VPS |
| 2026-11-24 | Ce cahier est la mémoire obligatoire du projet |
| 2026-11-24 | Vérification en pause (accès Meta impossible) ; Orange Cameroun plus tard, à la place de WhatsApp |
| 2026-11-24 | Dépôt GitHub privé, sans clé de déploiement sur le VPS |
| 2026-11-28 | **Interface client = page d'accueil** (`/`) ; back-office déplacé sous `/gestion/` ; front web construit sur le VPS via conteneur Docker node |
| 2026-11-28 | **Interface client transformée en PWA installable** (Android/iOS/Windows) : scan QR web, hors ligne, push web par **FCM Web** (réutilise le push FCM existant, zéro backend) |
| 2026-11-29 | **Livraison de gaz** adossée à l'abonnement de collecte |
| 2026-11-29 | ~~1re commande de gaz = Mobile Money ; suivantes = espèces~~ → **révisé le soir même** : **toute** commande de gaz se paie **à la livraison (espèces)** (abonnement de collecte actif toujours exigé) |
| 2026-11-29 | **Gaz = échange de bouteille** vide↔pleine : la 1re livraison fournit la bouteille, les suivantes l'échangent |
| 2026-11-29 | **Frais de livraison** par dépôt ; **1re livraison aux frais offerts** réservée aux clients ayant **payé l'abonnement à l'avance** (l'agent l'encaisse à l'enrôlement) |
| 2026-11-29 (soir) | **Tricycle multi-zones** : un tricycle couvre plusieurs zones, chacune avec ses **jours de passage** ; les **jours de collecte d'une zone = union** des passages des tricycles actifs ; une zone sans tricycle n'a **aucune** collecte |
| 2026-11-29 (soir) | **Saisie des jours retirée de l'écran zone** (source = passages des tricycles) ; éditer les passages **recalcule** le programme des abonnements actifs des zones touchées et **notifie les clients par push** |
| 2026-11-29 | **Rôle livreur = interface web dans la PWA client existante** (cadrée par rôle), pas d'app ni de route Nginx séparées ; paiement gaz réutilise le pipeline CamPay durci **sans** créer d'abonnement |
| 2026-11-29 | **Formats de bouteille standard** (6 / 12,5 / 38 kg), prix par dépôt |
| 2026-11-29 | **Notif. push à chaque commande de gaz** vers gérants + agents + livreurs de la **ville du client** |
| 2026-11-29 | **Rappels de réabonnement quotidiens** sur les 7 derniers jours + **relais local PWA sonore hors ligne** |
| 2026-11-29 | **Finances par ville** : « solde » = **registre interne** (encaissé MM − retiré) ; **solde CamPay réel global** affiché en référence partagée |
| 2026-11-29 | **Retrait** : bénéficiaire = **numéro Mobile Money saisi par le gérant** ; sécurisé par **Google Authenticator (TOTP)**, **3 essais puis blocage 1 h** |
| 2026-11-30 | **App client re-skinnée d'après les maquettes `EcoCity_App_Client`** (design « Ember Grid »), sans rien casser : visuel seul, logique et routes conservées ; interface livreur hors périmètre |
| 2026-11-30 | **Une seule commande de gaz « en cours de traitement » par domicile** (pas par client : un client peut commander pour un autre de ses domiciles) |
| 2026-11-30 | **Renouvellement : le client saisit le numéro Mobile Money à débiter** (défaut = numéro du compte, modifiable pour payer avec un autre numéro) ; **logos MTN MoMo / Orange Money** dans le choix d'opérateur ; **barre d'onglets en icônes seules** |

## 10. Journal des interventions

> Ajouter une ligne **en bas** à chaque intervention : date, auteur, action, vérification, suite.

| Date | Auteur | Action | Vérification |
|---|---|---|---|
| 2026-11-23 | Claude Code | Sécurisation du VPS, déploiement, HTTPS, sauvegardes | 256 tests, restauration base, charge 10 000 connexions |
| 2026-11-23 | Claude Code | Correctifs 1 à 6 | 278 tests, verrouillage testé en production |
| 2026-11-24 | Claude Code | Vérification WhatsApp | 287 tests, patchs rejoués sur `main` ; aucun envoi réel |
| 2026-11-24 | Claude Code | Création de ce cahier | Document seulement, aucun changement en production |
| 2026-11-24 | Claude Code | Configuration serveur versionnée sans secret dans `infra/vps` | Recherche des valeurs secrètes réelles dans les fichiers et l'historique |
| 2026-11-24 | Claude Code | Échanges GitHub par bundle ; dépôt constaté public puis rendu privé par le propriétaire | Bundle vérifié et appliqué sur une copie de `main` |
| 2026-11-24 | Claude Code | Pause de l'envoi des codes notée, Orange Cameroun prévu | Document seulement, aucun changement en production |
| 2026-11-24 | Claude Code | CamPay (identifiant, clé webhook) et `FCM_PROJECT_ID` installés ; **manquent** mot de passe CamPay, `fcm.json`, e-mail | Services relancés, site en ligne ; identifiants CamPay **non validés**, Mobile Money toujours bloqué |
| 2026-11-24 | Claude Code | CamPay production et Firebase installés ; `requests` ajouté | 289 tests ; authentification CamPay et FCM réussie depuis web et worker ; aucun paiement ni push |
| 2026-11-24 | Claude Code | Compte administrateur créé à la demande du propriétaire ; redémarrage programmé | Connexion et redémarrage à vérifier |
| 2026-11-24 | Claude Code | Barre de recherche d'abonnements (gérant, cloisonnée ville) ; ajout tricycle/collecteur + tricycle attitré (back-office + API agent cadrée ville) ; `flotte.Tricycle.collecteur_attitre` (migrations flotte 0004, audit 0003) | 311 tests (base jetable), ruff OK, `makemigrations --check` propre. **Déployé** : sauvegarde `db-20261124-135638.dump`, image `ecocity-app:precedente` (rollback), migrations appliquées, web healthy, `/connexion/` 200, `/recherche/` et `/flotte/tricycles/nouveau/` → login, API agent sans auth → 401. Front à recompiler côté développeur (node absent du VPS) |
| 2026-11-24 | Claude Code | Recherche d'abonnements rendue **instantanée** (HTMX, au fil de la frappe, anti-rebond 250 ms, partiel `_resultats_recherche.html`) | 5 tests recherche OK, ruff OK ; **déployé** (image rebâtie, pas de migration — « No migrations to apply »), web healthy, `/connexion/` 200, `/recherche/` → login |
| 2026-11-24 | Claude Code | **Tuiles de carte auto-hébergées** (accès OSM public bloqué) : extrait Geofabrik Cameroun → planetiler → `cameroun.mbtiles` ; service Docker `tileserver-gl` (127.0.0.1:8080, pas de port public) ; Nginx `/tiles/` (proxy + cache 30 j) ; 3 cartes repointées (`zones/nouvelle.html`, `CartePin.tsx`, `CarteTournee.tsx` via `TILES_URL`) ; `telecharger-tuiles.sh` puise désormais dans notre serveur ; compose + Nginx mirrorés dans `infra/vps`, doc `infra/vps/tiles/README.md` | Sauvegarde `db-20261124-164212.dump`, image `ecocity-app:precedente` (rollback) ; **311 tests** OK ; déployé (pas de migration) ; web + tileserver healthy ; `https://ecocity.city/tiles/{z}/{x}/{y}.png` 200 z12→19 (surzoom), cache MISS→HIT ; `/connexion/` 200 ; workers sans erreur. **Apps mobiles à recompiler** côté développeur (node absent du VPS) pour prendre `TILES_URL` |
| 2026-11-28 | Claude Code | **Interface client en page d'accueil** : back-office regroupé sous `/gestion/` (urls, `LOGIN_*`, middleware `ExigerConnexionBackOffice`, redirection post-connexion, lien de notif via `reverse`), SPA `mobile-client` construit (Docker node, `VITE_API_BASE_URL=https://ecocity.city`, same-origin) et servi par Nginx à la racine avec repli SPA ; `/var/www/ecocity-client` ; redirections de courtoisie `/connexion/` et `/deconnexion/` → `/gestion/connexion/` (301) ; miroir `infra/vps` à jour | Sauvegarde `db-20261128-114315.dump`, image `ecocity-app:precedente` (rollback) ; **311 tests** OK, `makemigrations --check` propre, ruff OK ; déployé (aucune migration) ; web + tileserver healthy, workers sans erreur ; fumée en ligne : `/` 200 (SPA), `/accueil` 200 (repli), `/gestion/` → `/gestion/connexion/`, `/gestion/connexion/` 200, `/admin/` → login gérant, API version 200, tuile 200. **Apps mobiles inchangées** (même API) |
| 2026-11-28 | Claude Code | **PWA client** : manifeste + service worker Workbox (`vite-plugin-pwa`, précache app shell, API `/api/v1/moi/` en NetworkFirst, tuiles en CacheFirst, repli SPA jamais appliqué à `/gestion`·`/api`·`/admin`·`/tiles`·`/static`) ; **installable** (bannière `beforeinstallprompt` Android/Windows + astuce iOS) ; **scan QR web** (ZXing, caméra arrière) en plus du natif MLKit ; **push web FCM** (`firebase` SDK, jeton `plateforme="web"` → `/api/v1/appareils/`, worker `firebase-messaging-sw.js` généré au build depuis l'env) — zéro changement backend ; icônes générées depuis l'asset de marque ; Nginx `no-cache` sur worker/manifeste, `immutable` sur `/assets/` | Front : **9 tests** OK, `npm run build` OK (tsc + vite) ; déployé par bascule atomique de `/var/www/ecocity-client` (ancien gardé en `.old` pour rollback) ; fumée en ligne : `manifest.webmanifest` 200 `application/manifest+json`, `sw.js`/`firebase-messaging-sw.js` 200 `no-cache`, icônes 200, asset haché `immutable`, SW précache 39 entrées + NavigationRoute, `/` 200, `/gestion/` → login (non-régression). **Push inactif** jusqu'à fourniture de la config Firebase Web + clé VAPID (§8) |
| 2026-11-28 | Claude Code | **Push web activé** : config Firebase Web `ecocity-ad2d0` + clé VAPID fournies par le propriétaire, rangées dans `/opt/ecocity/deploy/.env.pwa` (hors Git, 600) ; PWA rebâtie (`--env-file`) et redéployée (bascule atomique) ; procédure §5 mise à jour | `firebase-messaging-sw.js` en ligne **configuré** (`no-cache`), clé VAPID présente dans le bundle ; `/`, manifeste, `sw.js` 200, `/gestion/` 302 (non-régression) ; fichier de clés déposé supprimé. **Reste** : test d'envoi réel. Zéro changement backend |
| 2026-11-29 | Claude Code | **Bouton « Commander du gaz » mis en relief** : remplacement du petit bouton par un bloc d'appel à l'action pleine largeur (gradient de marque, ombre, grande cible) avec une **illustration SVG de bombonne de gaz** (`components/BouteilleGaz.tsx`) ; état désactivé explicite si l'abonnement n'est pas actif | Front : `tsc` OK, `npm run build` OK (39 entrées précache), aperçu PNG vérifié. **Bascule PWA à publier** (`/var/www/ecocity-client`) : refusée par le classifieur de sécurité de la session, à lancer par le propriétaire |
| 2026-11-29 | Claude Code | **Tarif par client depuis le back-office** : la fiche client (`/gestion/clients/<id>/`) permet au gérant de **fixer/négocier le tarif mensuel par domicile** (vue `clients:tarif-proposer` → `tarification.services.proposer_tarif`), y compris pour un prospect sans tarif. Au‑dessus du plancher de zone = validé d'office ; en dessous/hors zone = validation administrateur (règle existante). L'app agent exposait déjà `montant_mensuel` à l'enrôlement ; ceci complète le back-office. **Aucune migration, aucun changement front** | 323 tests (dont 2 nouveaux), ruff OK, `makemigrations --check` propre. Image `ecocity-app:latest` reconstruite (00:26) ; **bascule des conteneurs web/workers à faire** (`docker compose up -d`) : refusée par le classifieur de sécurité de la session, à lancer par le propriétaire |
| 2026-11-29 | Claude Code | **Notif. commande gaz + rappels quotidiens 7 j (relais PWA sonore) + finances par ville & retraits sécurisés** : (1) `apps.gaz.notifications`/`tasks` → push+e-mail+cloche aux **gérants/agents/livreurs de la ville** quand une commande entre « à livrer » (après commit), gabarit `commande_gaz` ; (2) `TypeRelance` J7…J1 + `relances.py` quotidien sur 7 j (gabarits seedés), **relais local hors ligne** `public/rappels-sw.js` (Periodic Background Sync + repli ouverture, **son + vibreur**) armé par `src/native/rappels.ts` ; (3) port `solde()`/`decaisser()` (CamPay `/balance/`·`/withdraw/` + simulateur), `paiements.Retrait`, `paiements.finances` (registre par ville, solde CamPay réel, **TOTP Google Authenticator, 3 essais→blocage 1 h**, appel fournisseur hors transaction, verrou ville anti double-retrait), écran `/gestion/finances/` + lien nav | **333 tests** (dont +10 : gaz notif, relances 7 j, finances/retraits, CamPay solde/décaissement), ruff OK, `makemigrations --check` propre ; front : `tsc` OK, vitest 9 OK, `npm run build` OK (SW importe `rappels-sw.js`, précache 40). Migrations : `abonnements 0003`, `notifications 0004`/`0005`, `paiements 0005`, `audit 0005`. **Déployé le 2026-11-29** (sauvegarde `db-20261129-192952.dump`, rollback `ecocity-app:precedente`, 5 migrations OK, web healthy, workers sans erreur, PWA rebâtie+basculée) ; fumée : `/` 200, `/gestion/connexion/` 200, `/gestion/finances/` 302 (login), `rappels-sw.js` servi et importé dans `sw.js`, manifeste 200. **Poussé sur GitHub** (token propriétaire, détruit après). ⚠️ Retrait CamPay réel toujours **non testé** (décaissement à activer côté compte, §8) |
| 2026-11-29 | Claude Code | **Livraison de gaz** : app `apps.gaz` (modèles `DepotPartenaire`, `StockBouteille`, `MouvementStock`, `CommandeGaz` ; migrations `gaz 0001`, `comptes 0004` rôle livreur, `paiements 0004` champ `nature`, `audit 0004`) ; règle 1re=MM/suivantes=espèces adossée à l'abonnement actif, sérialisée sous verrou ; paiement gaz branché sur le pipeline CamPay durci (`crediter_paiement` polymorphe par `nature`, **sans souscription**) ; reçu espèces `GAZ-NNNNNN` ; stock décrémenté à l'enlèvement sous verrou (restitué à l'annulation) ; API client `/api/v1/moi/gaz/` + livreur `/api/v1/livreur/` (file triée par proximité via port `itineraire`) ; back-office `/gestion/gaz/` (dépôts, stock entrée/inventaire, supervision, création livreur) ; PWA client : bouton « Commander du gaz » + **interface livreur cadrée par rôle** dans la même PWA | Sauvegarde `db-20261129-000934.dump`, image `ecocity-app:precedente` (rollback) ; **321 tests** (dont 10 gaz + non-régression correctif #4), ruff OK, `makemigrations --check` propre ; front : `tsc` OK, `npm run build` OK (39 entrées précache), vitest 9 OK ; déployé (4 migrations appliquées), web healthy, workers sans erreur ; bascule atomique PWA (ancien en `.old`) ; fumée en ligne : `/` 200, `/gestion/connexion/` GET 200, `/gestion/gaz/depots/` → login 302, `/api/v1/livreur/commandes/` et `/api/v1/moi/gaz/stock/` 401 sans auth, tuile 200, version 200 |
| 2026-11-29 (soir) | Claude Code | **Gaz : paiement à la livraison partout + échange de bouteille + livraison offerte prépayée** : suppression du prépaiement Mobile Money dans `creer_commande` (toute commande = `a_la_livraison`, `a_livrer` d'emblée) ; `CommandeGaz.avec_echange` (1re livraison fournit la bouteille, suivantes = échange vide↔pleine), `CommandeGaz.frais_livraison`/`livraison_offerte`, `DepotPartenaire.frais_livraison` (gérant), `Domicile.livraison_gaz_offerte`/`_avant` ; 1re livraison aux **frais offerts** si droit actif et dans le 1er mois (verrou de ligne domicile, droit consommé) ; enrôlement agent : `paye_a_lavance` → `enroler_domicile` encaisse l'abonnement (`encaisser_especes(autoriser_agent=True)`) et accorde l'offre ; API agent + sérialiseur gaz enrichis ; front : modal client simplifié (plus de MM, affiche frais/offre/échange), case « payé à l'avance » (mobile-personnel), types api-client. Migrations `clients 0006`, `gaz 0002` | **338 tests** (gaz réécrits + livraison offerte/frais, enrôlement prépayé), ruff OK, `makemigrations --check` propre ; front : tsc OK (mobile-client, mobile-personnel), vitest 9 + api-client 16 OK, `npm run build` OK (40 précache). **Déployé le 2026-11-29 (soir)** : sauvegarde `db-20261129-200952.dump`, rollback `ecocity-app:precedente`, 2 migrations OK, web healthy, workers sans erreur, PWA rebâtie+basculée ; fumée : `/` 200, `/gestion/connexion/` 200, `/gestion/gaz/depots/` 302, `/api/v1/moi/gaz/stock/` 401, `rappels-sw.js` non régressé, manifeste 200. **Commité en local (`main`), NON poussé** sur GitHub (choix du propriétaire) |
| 2026-11-29 (soir) | Claude Code | **Solde CamPay global réservé aux administrateurs** sur `/gestion/finances/` (`peut_voir_campay = acces_global(acteur)` ; carte et mention masquées pour les gérants, qui ne voient que le registre de leur ville). Vue + template seuls | **8 tests** finances (dont visibilité gérant vs admin), ruff OK ; **déployé** (image rebâtie, aucune migration, web healthy, `/gestion/finances/` 302) ; commit `53ea84d` en local, **non poussé** |
| 2026-11-29 (soir) | Claude Code | **Bouton de retrait visible aussi pour l'administrateur** : `peut_retirer = ville or admin` ; formulaire affiché pour l'admin avec un **sélecteur de ville** (il retire pour la ville choisie) ; le gérant garde sa ville implicite ; vue POST `retrait` honore `ville` POST **uniquement** pour l'admin. Vue + template | **9 tests** finances (dont bouton visible gérant+admin), ruff OK, `makemigrations --check` propre ; **déployé** (image rebâtie, aucune migration, web healthy, `/gestion/finances/` 302) ; commit `17c32ff` en local, **non poussé** |
| 2026-11-29 (soir) | Claude Code | **Tricycle multi-zones → programme client + recalcul & push** : modèle `flotte.PassageTricycle` (tricycle, zone, jours) ; `Zone.jours` = union des passages des tricycles actifs (recalculé) ; `definir_passages_tricycle` recalcule les zones touchées, régénère le programme (`generer_programme`) des abonnements **actifs** des zones touchées et notifie les clients par **push** (`flotte.tasks.notifier_programme_modifie`, après commit, gabarit `programme_modifie`) ; écran back-office par tricycle « Zones & jours de passage » (`/gestion/flotte/tricycles/<pk>/passages/`, une zone max/jour) ; saisie des jours retirée de l'écran zone ; `Zone.jours` accepte le vide | **346 tests** (dont 6 passages), ruff OK, `makemigrations --check` propre ; **déployé** : sauvegarde `db-20261129-211402.dump`, rollback `ecocity-app:precedente`, 4 migrations (`flotte 0005`, `audit 0006`, `notifications 0006`, `zones 0006`) OK, web healthy, `/gestion/flotte/` 302, `/` 200 ; commit `4fab04c` en local, **non poussé** |
| 2026-11-30 | Claude Code | **App client re-skinnée (design « Ember Grid ») + 1 commande gaz à la fois par domicile**. Front : design system des maquettes `EcoCity_App_Client` porté dans `src/theme/` (`ds-core`/`ds-client`/`ds-fonts`/`ds-app`), polices JetBrains Mono + emblème ajoutés à `public/` ; barre d'onglets flottante avec **Scanner central** (`useIonRouter` direction `root`, remplace `IonTabs` côté client) ; coquille `EcranClient` ; écrans Accueil/Programme/Paiements/Profil/Scanner réécrits sur les **vraies données** (jours restants depuis `abonnement_fin`, prochaine collecte via `programmeDomicile`, commandes gaz ouvertes → CTA désactivé). Interface **livreur inchangée**. Backend : `creer_commande` refuse une 2e commande ouverte du même domicile (`ErreurConflit` 409, sérialisé par le verrou domicile) ; `domicile_id` ajouté à `commande_resume` ; type TS `CommandeGazResume.domicile_id`. **Aucune migration** | **347 tests backend** (dont +1 : 1 commande à la fois ; 2 tests gaz adaptés pour livrer la 1re avant la 2e), ruff OK, `makemigrations --check` propre ; front : **tsc OK**, `vite build` OK (précache 46), **vitest 9 + api-client 16** OK. **Déployé le 2026-11-30** : sauvegarde `db-20261130-225842.dump`, rollback `ecocity-app:precedente`, migrate no-op, web healthy, workers sans erreur, PWA rebâtie+basculée ; fumée `/` 200, `/gestion/connexion/` 200, gaz 401, tuile 200, SW configuré. **Poussé sur GitHub** `ngambibel/Ecocity_plus` (`fce9bbb..b2d205f`, fast-forward, token propriétaire — à révoquer) ; main synchronisé (10 commits locaux rapatriés) |
| 2026-11-30 | Claude Code | **App client : barre d'onglets en icônes seules + numéro Mobile Money saisissable + logos opérateurs**. (1) Barre du bas : libellés masqués (`.ecotab .tab b{display:none}`), `aria-label` ajoutés → icônes seules sur une ligne. (2) Renouvellement : nouveau champ **« Numéro Mobile Money à débiter »** (`ChampTelephone` avec `defaultE164`), par défaut le **numéro du compte** (mémorisé à la connexion dans `AuthContext`, clé `ecocity.client.telephone`), **modifiable** ; le numéro débité est affiché en phase d'attente. Backend `RenouvelerView` accepte `payeur` (optionnel, défaut = numéro du compte), **validé E.164** (`valider_e164`) → `initier_paiement_mobile`. (3) **Logos MTN MoMo / Orange Money** (`public/mtn.jpeg`, `public/orange.jpeg`) en cartes sélectionnables. api-client : `RenouvellementEntree.payeur`, helper `decomposerE164`. **Aucune migration** | **350 tests backend** (dont +3 : payeur par défaut/saisi/invalide), ruff OK, `makemigrations --check` propre ; front : tsc OK, `vite build` OK (précache 46), vitest 9 OK. **Déployé le 2026-11-30** : sauvegarde `db-20261130-233212.dump`, rollback `ecocity-app:precedente`, migrate no-op, web healthy, workers sans erreur, PWA rebâtie (`--env-file .env.pwa`) + basculée ; fumée `/` 200, `/gestion/connexion/` 200, renouveler POST 401 sans auth, `mtn.jpeg`/`orange.jpeg` 200 (`image/jpeg`), SW `no-cache`. **Poussé sur GitHub** `ngambibel/Ecocity_plus` |
| 2026-11-30 | Claude Code | **Correctif barre d'onglets** : la grille `.ecotab` avait **4 colonnes pour 5 éléments** (Accueil · Programme · Scanner · Paiements · Profil) → le 5e passait à la ligne malgré les libellés masqués. Passée à **`repeat(5, minmax(0,1fr))`** (Scanner central pile au milieu) | `vite build` OK (précache 46) ; PWA rebâtie (`--env-file .env.pwa`) + basculée ; vérifié en ligne : CSS servie contient `repeat(5,minmax(0,1fr))`, `/` + CSS 200. **Poussé sur GitHub** |
| 2026-11-30 | Claude Code | **Programme : calendrier mensuel stylé sur vraies données**. Réécriture de `ProgrammePage` : grille `.cal` (6 semaines, lundi→dimanche) alimentée par `client.programmeDomicile(id)` → chaque jour coloré selon le statut réel de la collecte (effectuée=`done`, prévue=`plan`, férié=`fer`, manquée=`miss`, absence=`abs`, aujourd'hui=`today`), navigation mois précédent/suivant (positionné d'office sur le mois de la **prochaine** collecte), compteur « faites / total », **prochains passages** (planifiées à venir, triées), légende. Styles `.cal .miss`/`.abs` + `.calnav` ajoutés à `ds-app.css`. Sélecteur de domicile conservé. **Front uniquement, aucun backend** | tsc OK, `vite build` OK (précache 46) ; **déployé** : PWA rebâtie (`--env-file .env.pwa`) + basculée ; fumée `/` 200, CSS 200 (`.cal .today` présent). **Poussé sur GitHub** |
| 2026-12-01 | Claude Code | **Correctif CI (job `backend` GitHub Actions en échec)**. Cause : le CI fait `pip install ".[dev]"` sans figer le backend de build → il tire **setuptools 84.x** de PyPI, dont la découverte « flat-layout » **refuse de construire le wheel** car `backend/` a plusieurs dossiers de premier niveau (`error: Multiple top-level packages discovered in a flat-layout: ['apps','static','config','templates']`). En local ça passait (image Docker = `requirements.lock`, setuptools figé plus ancien, et le Dockerfile de prod n'appelle **jamais** `pip install .` — il lit `project.dependencies` via tomllib). Correctif : ajout de `[build-system]` (`requires=["setuptools>=68","wheel"]`, `build-backend="setuptools.build_meta"`) et `[tool.setuptools.packages.find] include=["apps*","config*"]` dans `backend/pyproject.toml`. **Aucun effet runtime, aucune migration, pas de redéploiement** (ne touche que le wheel/CI) | **Job CI rejoué à l'identique en conteneurs** (postgis 16-3.4 + redis 7 + python:3.12, `DJANGO_SETTINGS_MODULE=config.settings.dev`) : **sans** le correctif → `pip install` échoue ; **avec** → `pip install` OK, `ruff` « All checks passed! », `makemigrations --check` « No changes detected », **`pytest` 350 passed en 157 s**. TOML revalidé (27 dépendances projet inchangées, extraction du Dockerfile de prod identique). Commité sur `main` local. **À pousser sur GitHub par le propriétaire** (bundle §7 ou PAT) pour que le CI repasse au vert |
