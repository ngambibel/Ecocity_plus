# Cahier de rapport de construction — EcoCity (collecte de déchets à domicile)

> Journal de bord de la construction de l'application. **Une note est consignée ici à la fin de chaque étape terminée.**
> Projet : monolithe modulaire Django 5.2 + DRF + PostGIS + Celery, back-office HTMX, 2 apps Capacitor (Personnel, Client).
> Références : `Scenario_collecte_dechets.pdf`, `Architecture_Django_collecte_dechets.pdf`, `Plan de construction.pdf` (21–22 oct. 2026).

## Règles valables pour toutes les étapes
1. **Une étape est finie quand ses tests passent**, pas quand les écrans s'affichent.
2. **Back-end d'abord, écran ensuite** : chaque service métier est codé et testé avant d'être relié à un écran.
3. **Rien en production sans le pilote** : l'argent réel (CamPay) arrive seulement après le pilote sur une zone.

Une tâche est « finie » quand : le service est couvert par des tests, l'action sensible est journalisée,
l'écran est branché sur ce service (jamais de règle métier dans la vue), et la CI est verte.

## Suivi des étapes
| # | Étape | Statut | Terminée le |
|---|---|---|---|
| 0 | Audit back-office & cadrage | ✅ Terminée | 2026-10-22 |
| 1 | Fondations dépôt & infra | ✅ Terminée | 2026-10-24 |
| 2 | Socle (core, comptes, audit, integrations, notifications) | ✅ Terminée | 2026-10-24 |
| 3 | Référentiel (zones, clients, QR, tarification) | ✅ Terminée | 2026-10-24 |
| 4 | Abonnements, programme, jours fériés, absences | ✅ Terminée (back-end) | 2026-10-24 |
| 5 | App Personnel hors ligne | ✅ Terminée (back-end + API + écrans live + app mobile Ionic/React) | 2026-10-31 |
| 6 | Pilote sur une zone | ✅ Logiciel du pilote livré (collecte réelle = opérationnel) | 2026-10-31 |
| 7 | Paiements CamPay, relances, app client | ✅ Terminée (code) — vrais SMS/FCM + porte prod à l'exploitation | 2026-11-01 |
| 8 | Flotte, réclamations, rapports & tableaux de bord | ✅ Terminée (code) — marges validées 1 mois réel à l'exploitation | 2026-11-01 |
| 9 | Optimisation | ⏳ À venir | — |
| 10 | Cloisonnement multi-ville | ✅ Terminée (code) | 2026-11-23 |

---

# Étape 0 — Audit du back-office existant et cadrage
**Date : 2026-10-22 · Statut : ✅ Terminée**

## Objectif
Avant d'écrire une ligne de Django, savoir exactement quels écrans du back-office existant servent,
lesquels manquent, et comment ils seront branchés.

## 0.1 — Décision de voie : **Voie A** (templates Django + HTMX)
Vérification du code des maquettes (`EcoCity_Design/1_pages_html/`) :
- HTML/CSS **statique** : `<!doctype html>`, feuille `assets/eco.css`, icônes en masques CSS (`<i class="ic i-dash">`), polices locales (Sora, Inter, JetBrains Mono).
- **Aucune trace** de React / Vue / Angular / Next (recherche `react|vue.js|angular|__NEXT|data-reactroot` → vide).

➡️ **Conclusion : Voie A.** On découpe en `base.html` + blocs Django, interactions en **HTMX + Alpine.js**, appel direct de la couche services. Pas de 2ᵉ SPA à maintenir.

## 0.2 — Composants réutilisables repérés (→ `templates/components/`)
Classes récurrentes dans les maquettes, à transformer en gabarits partiels Django :

| Composant | Classe CSS | Occurrences | Usage |
|---|---|---|---|
| Carte / panneau | `.card` | 135 | conteneur de section partout |
| Ligne de données | `.row` | 435 | lignes de tableaux et listes |
| Puce de statut | `.chip` | 235 | statuts (Actif, En grâce, Suspendu…) |
| Bouton | `.btn` | 169 | actions |
| Carte Leaflet | `.map` | 34 | zones, tournées en direct |
| Carte d'indicateur | `.kpi` | 29 | tableau de bord, rentabilité |
| Graphique | `.chart` | 21 | indicateurs (Chart.js) |
| Étiquette | `.tag` | 22 | catégories |
| Onglets | `.tabs` | 13 | navigation interne de fiche |
| Filtres | `.filter` | 2 | listes filtrables |

Identité (depuis `EcoCity_Design/README.md`) : Braise `#C2410C`, Orange `#F26A1B`, Flamme `#FF8A3D`, Ambre `#FFB547`, fond `#0B090C` ; cyan live `#38D6FF`, menthe `#34E0A1`, rose `#FF5C7A`, violet `#A98BFF`. Polices : Sora (titres), Inter (UI), JetBrains Mono (montants/références). Responsive : ≥1100px menu latéral, 641–1100px barre d'icônes 76px, ≤640px barre horizontale.

## 0.3 — Inventaire des écrans back-office (22 pages) → besoin → étape du plan
| # | Page (maquette) | Route Django | Rôles | Besoin scénario | Étape |
|---|---|---|---|---|---|
| 01 | Connexion.html | /connexion | tous | Auth + 2FA | 2 |
| 02 | TableauDeBord.html | / | adm, sup | Tableau de bord du jour | 8 (live dès 5) |
| 03 | Rentabilite.html | /rentabilite | adm | Indicateurs & marges | 8 |
| 04 | Tournees.html | /tournees | sup | Planning des tournées | 4 (planning) / 5 (live) |
| 05 | TourneeLive.html | /tournees/<id> | sup | Tournée en direct | 5 |
| 06 | Decisions.html | /decisions | sup | File de décisions (absent/poubelle) | 5 |
| 07 | Reclamations.html | /reclamations | sup | Contestations sous 48h | 8 |
| 08 | Clients.html | /clients | adm, sup | Liste clients | 3 |
| 09 | ClientFiche.html | /clients/<id> | adm, sup | Fiche client & domiciles | 3 |
| 10 | Absences.html | /absences | adm, sup | Saisie/annulation d'absences | 4 |
| 11 | Relances.html | /relances | sup | À relancer / reconquête | 7 |
| 12 | Zones.html | /zones | adm | Carte des zones (dessin) | 3 |
| 13 | JoursFeries.html | /jours-feries | adm | Calendrier fériés + décisions | 4 |
| 14 | Tarification.html | /tarification | adm | Tarifs planchers & remises | 3 |
| 15 | QrCodes.html | /qr-codes | adm | Stock de QR | 3 |
| 16 | Paiements.html | /paiements | adm, sup | Paiements (espèces d'abord) | 4 (espèces) / 7 (CamPay) |
| 17 | Flotte.html | /flotte | adm, sup | Tricycles, carburant, maintenance | 8 (min. en 5) |
| 18 | Utilisateurs.html | /utilisateurs | adm | Gestion utilisateurs & rôles | 2 |
| 19 | Notifications.html | /notifications | adm | Gabarits de messages | 2 |
| 20 | Rapports.html | /rapports | adm | Exports Excel/PDF | 8 |
| 21 | Audit.html | /audit | adm | Journal d'audit | 2 |
| 22 | Parametres.html | /parametres | adm | Paramètres (GPS, grâce, horaires) | 2 / 4 |

## 0.4 — Inventaire des écrans app Client (14 pages, Capacitor)
| Page | Besoin | Étape |
|---|---|---|
| Connexion.html | Auth client (mode à trancher) | 7 |
| Accueil.html | Accueil / mes domiciles | 7 |
| Programme.html | Programme de collecte d'un domicile | 7 |
| Activite.html | Historique de passages | 7 |
| Passage.html | Détail d'un passage + contestation | 7 / 9 |
| Renouveler.html | Renouvellement (bouton) | 7 |
| Scanner.html | Scanner le QR du domicile | 7 |
| LienPaiement.html | Lien de paiement (enrôlement) | 7 |
| PaiementAttente.html | Attente de validation opérateur | 7 |
| PaiementConfirme.html | Confirmation d'abonnement | 7 |
| Paiements.html | Historique des paiements | 7 |
| Signaler.html | Signalement problème / absence | 9 |
| Profil.html | Profil client | 7 |

> Note : l'app **Personnel** (agent, collecteur, superviseur) n'a pas encore de maquettes dédiées ; elle sera construite à l'Étape 5 (Capacitor + Ionic) à partir des règles de l'architecture §8.

## 0.5 — Décisions bloquantes : tranchées (défauts) ou à confirmer
| Décision | Position retenue pour démarrer | À confirmer par toi |
|---|---|---|
| Voie back-office | **A — templates + HTMX** (déterminé) | ✔ acté |
| Qui enregistre les absences | **Administrateur + superviseur** (le scénario autorise les deux) | avant Étape 4 |
| Durée de grâce | **3 jours** (valeur du scénario) | avant Étape 4 |
| Connexion client | à décider (code SMS / lien e-mail / mot de passe) | avant Étape 7 |
| Framework mobile | Ionic (React ou Vue) | avant Étape 5 |
| Hébergeur + stockage objet | MinIO en local ; hébergeur à mesurer (latence Cameroun) | avant Étape 6 |
| Contrat CamPay (frais, plafonds, webhook) | adaptateur + simulateur d'abord | avant Étape 7 |
| Proche paie pour un domicile | **Non** par défaut (contrôle d'appartenance strict) | avant Étape 7 |
| Férié annulé avec prolongation | **Compensation en fin de période** (proposé) | avant Étape 4 |
| Client absent compté « effectué » | **Inclus dans la prime** (il s'est déplacé) | avant Étape 8 |
| Conservation photos/positions | 12 mois (proposé) | avant Étape 9 |

Aucune de ces décisions ne bloque les Étapes 0 et 1 : on démarre avec les défauts et on confirme au fil de l'eau.

## 0.6 — Livrables de l'étape
- ✅ Voie tranchée : **A**.
- ✅ Inventaire complet des 22 écrans back-office + 14 écrans client, mappés besoin → étape.
- ✅ Composants réutilisables repérés.
- ✅ Décisions bloquantes listées avec défauts de démarrage.
- ✅ Outillage machine vérifié : Python 3.14 (le projet tournera en 3.12 via Docker), Docker 29.7 + Compose v5.5, git 2.50, node 24.16.

## Prochaine étape
**Étape 1 — Fondations du dépôt et de l'infrastructure.** Critère de fin : `docker compose up` lance tout l'environnement, le back-office s'affiche servi par Django, et la CI refuse un code non testé.

---

# Étape 1 — Fondations du dépôt et de l'infrastructure
**Date : 2026-10-24 · Statut : ✅ Terminée**

## Objectif
Un environnement reproductible : `docker compose up` lève toute la pile, Django sert le
back-office, et la CI refuse un code non testé ou non linté.

## 1.1 — Arborescence posée
- `backend/` : projet Django (`config/` réglages par environnement base/dev/staging/prod,
  `apps/core/`, `templates/`, `static/`, `tests/`, `Dockerfile`, `pyproject.toml`, `conftest.py`).
- `infra/` : `docker-compose.yml` (postgres PostGIS, redis, minio, web, 3 workers Celery, beat),
  `Caddyfile` (reverse-proxy TLS).
- Racine : `.env.example`, `.gitignore`, `.github/workflows/ci.yml`.

## 1.2 — Choix techniques figés à l'Étape 1
- **Django 5.2 + DRF + GeoDjango (PostGIS)**, Python 3.12 dans le conteneur.
- **Réglages par environnement** (`config/settings/{base,dev,staging,prod}.py`), secrets via
  `django-environ`. Invariants : `TIME_ZONE="Africa/Douala"`, `USE_TZ=True`, argent en entiers FCFA.
- **Celery 4 files** (`critique`, `notifications`, `lourd`, `defaut`) + `django-celery-beat`.
- **API** : DRF + SimpleJWT + drf-spectacular (schéma OpenAPI), pagination curseur.
- **Statique** : WhiteNoise (manifeste en prod, stockage simple en dev/tests).
- `core.0001_extensions` active les extensions PostgreSQL `postgis` et `btree_gist`
  (préalable aux géométries et aux contraintes d'exclusion de l'Étape 4).

## 1.3 — Pièges d'environnement traités (machine de dev)
- **Proxy TLS d'entreprise** : `pip install` échoue dans le conteneur (CA absente) →
  `--trusted-host` + timeouts/retries dans le `Dockerfile`.
- **Ports hôte occupés** par un autre projet → publication décalée : **5433** (pg), **6380** (redis),
  **8001** (web) ; ports internes inchangés.
- `hypothesis` retiré des deps dev (index tronqué via le proxy), à réintroduire à l'Étape 4.

## 1.4 — Vérification (critère de fin, le 2026-10-24)
Pile lancée via `docker compose -f infra/docker-compose.yml up` :
- `migrate` : appliquées (admin, auth, contenttypes, core, django_celery_beat, sessions).
- `pytest` : **3 passed** (réglages FCFA/TZ, back-office servi, schéma OpenAPI).
- `ruff check .` : **All checks passed**.
- `makemigrations --check --dry-run` : **No changes detected**.
- HTTP réel : `GET /` → **200** (HTML contient « EcoCity »), `GET /api/schema/` → **200**.

## 1.5 — Livrables de l'étape
- ✅ `docker compose up` lève postgres/redis/minio/web/workers/beat.
- ✅ Back-office servi par Django (thème EcoCity) et schéma OpenAPI exposé.
- ✅ CI (ruff + migrations manquantes + pytest) prête à refuser un code non conforme.

## Prochaine étape
**Étape 2 — Socle : `core`, `comptes`, `audit`, `integrations`, `notifications`.**
Critère de fin : modèle de base + utilisateur à 5 rôles + journal d'audit + ports d'intégration
(avec simulateurs) + envoi multicanal, chacun couvert par des tests, CI verte.

---

# Étape 2 — Socle : core, comptes, audit, integrations, notifications
**Date : 2026-10-24 · Statut : ✅ Terminée**

## Objectif
Poser les cinq applications de la couche socle (architecture §3) dont dépend tout le
reste : identité technique, comptes et rôles, traçabilité, ports vers l'extérieur, et
envoi de messages — **back-end d'abord, chaque service testé**.

## 2.1 — `core` (modèle de base, argent, dates, exceptions)
- `ModeleBase` (abstrait) : `id` UUID, `cree_le`, `modifie_le` — hérité par tous les modèles.
- `money` : **FCFA = entiers** (pas de centimes). `MontantFCFAField` (BigInteger + validateur ≥ 0),
  `valider_fcfa` (refuse `1500.5`, `"1500"`, `True`…), `formater_fcfa` (`1500 → « 1 500 FCFA »`,
  espace fine insécable U+202F, convention française).
- `dates` : `aujourdhui()` ancré sur **Africa/Douala** (00 h 30 UTC = déjà le lendemain à Douala),
  `jour_semaine()` (0 = lundi, convention des zones).
- `exceptions` : `ErreurMetier` + `ErreurValidation / ErreurAutorisation / ErreurIntrouvable /
  ErreurConflit` — levées par les services, jamais une `Exception` nue dans le métier.

## 2.2 — `comptes` (utilisateur à 5 rôles, appareils, auth)
- `Utilisateur` (`AbstractBaseUser` + `PermissionsMixin` + `ModeleBase`) : **connexion par téléphone**
  E.164 (unique, validé), e-mail, nom, `role`, `is_active` (« actif »). `AUTH_USER_MODEL` basculé.
- 5 rôles (`Role`) : **administrateur, superviseur, agent (commercial), collecteur, client**.
  Propriétés métier : `est_personnel_web` (admin/sup → 2FA), `peut_voir_montants`
  (**le collecteur ne voit jamais les montants**, §2).
- `Appareil` : un enregistrement par (utilisateur, appareil) ; **au plus un actif** par utilisateur,
  garanti en base (contrainte d'unicité partielle) + service `enregistrer_appareil()` qui bascule
  atomiquement l'appareil actif.
- Fondation 2FA : `django-otp` (+ `otp_totp`) et `OTPMiddleware` installés ; endpoints **JWT**
  `/api/v1/auth/token/` et `…/rafraichir/` (SimpleJWT). Admin Django adapté au modèle téléphone.

## 2.3 — `audit` (journal des actions sensibles)
- `JournalAudit` : acteur, action, objet visé (GenericFK polymorphe), `avant`/`apres` (JSON),
  adresse IP — **en ajout seul** (modification et suppression interdites dans `save`/`delete`
  et dans l'admin). 8 actions sensibles de référence (§11 : modif tarif, paiement espèces,
  annulation collecte, décision férié, absence, décision absent, réaffectation, désactivation).
- Service unique `journaliser(...)` (refuse une action hors liste ; acteur « système » autorisé).

## 2.4 — `integrations` (ports + simulateurs)
- Ports abstraits (§9) : `PasserellePaiement`, `PasserelleSMS`, `PasserelleEmail`,
  `PasserellePush`, `CalculItineraire`. Résultats normalisés (`ResultatPaiement`, `ResultatEnvoi`).
- Simulateurs de dev (aucun fournisseur/argent réel) : paiement (en attente / échec si ≤ 0),
  SMS, e-mail, push (refus si jeton absent), itinéraire **plus proche voisin** (§4 v1).
- `settings.INTEGRATIONS` associe un nom logique → classe d'adaptateur ; `registry.passerelle(nom)`
  instancie l'implémentation configurée. Le métier ne connaît jamais CamPay/FCM.

## 2.5 — `notifications` (gabarits + envoi multicanal)
- `ModeleMessage` (gabarit unique par (événement, canal)), `Message` (suivi : en attente →
  envoyé / reçu / échec, identifiant fournisseur, tentatives, erreur). Canaux : push, e-mail, SMS.
- Service `notifier(destinataire, evenement, contexte)` : **push + e-mail par défaut**, SMS seulement
  si demandé (réservé aux cas critiques) ; rend le gabarit (variable manquante → `ErreurValidation`),
  ignore un canal sans gabarit ou sans adresse, trace chaque envoi. Tâche Celery `notifier_async`
  (file `notifications`).

## 2.6 — Vérification (critère de fin, le 2026-10-24)
Volume Postgres réinitialisé (bascule `AUTH_USER_MODEL`), migrations régénérées proprement, puis :
- `pytest` : **45 passed** (core 6+3, comptes 4+4, audit 4, integrations 6, notifications 5, smoke 3…).
- `ruff check .` : **All checks passed**.
- `makemigrations --check --dry-run` : **No changes detected**.
- HTTP réel : `/` → 200, `/admin/` → 302 (login), `/api/schema/` → 200,
  `POST /api/v1/auth/token/` → 400 sur identifiants vides (endpoint vivant).

## 2.7 — Reste à câbler plus tard (hors critère de fin du socle)
- Écran **Connexion** + **enforcement** 2FA (vérification OTP exigée) pour le web : à brancher avec
  le back-office (décision « mode de connexion client » encore à trancher, cf. Étape 0).
- Adaptateurs réels (CamPay, Anymail, FCM) : Étape 7.

## Prochaine étape
**Étape 3 — Référentiel : zones, clients, domiciles, QR codes, tarification.**
Critère de fin : zones (polygones, jours, prix plancher) + clients/domiciles (plusieurs par client)
+ stock de QR + fiches tarifaires, services testés, écrans back-office correspondants branchés.

---

# Étape 3 — Référentiel : zones, clients, domiciles, QR codes, tarification
**Date : 2026-10-24 · Statut : ⏳ Back-end terminé et testé — écrans back-office à brancher ensuite**

## Objectif
Le cœur « données de référence » de la couche Référentiel (architecture §3). **Back-end
d'abord** : modèles + services métier + tests ; les écrans (Zones, Clients/Fiche, QrCodes,
Tarification) seront branchés dans la sous-étape suivante (Voie A, templates + HTMX).

## 3.1 — `zones` (secteurs géographiques)
- `Zone` : `code`, `nom`, `polygone` **MultiPolygon geography SRID 4326**, `jours`
  (`ArrayField`, 0 = lundi), `prix_plancher` (FCFA), `capacite_cible`, `actif` ; historisée
  (django-simple-history).
- Services : `creer_zone()` **refuse le chevauchement** entre zones actives (`intersects`) ;
  `zone_pour_point()` = point-dans-polygone (`covers`, lookup supporté par geography).
- Décision de layering : le champ « tricycle principal » de la zone est **reporté à l'Étape 8**
  (app `flotte`) pour éviter une dépendance circulaire zones↔flotte.

## 3.2 — `clients` (Client, Domicile, QrCode)
- `Client` : `nom`, `telephone` Mobile Money (E.164), `email`, `parrain` ; **statut global calculé**
  (Actif si au moins un domicile l'est, sinon meilleur statut présent).
- `Domicile` (porte le cycle de vie, §2) : `position` **Point geography**, `precision_gps`, `zone`,
  `repere`, `volume` (petit/moyen/gros), `statut` (Prospect→Actif→En grâce→Suspendu→Résilié + Absent),
  `actif`/`actif_depuis`/`actif_jusquau`. **Plusieurs domiciles par client.**
- `QrCode` : **jeton aléatoire 128 bits** (`secrets.token_hex(16)`), statut libre/attribué/désactivé,
  lié au domicile — **aucun nom/tarif/numéro dans le QR** ; remplaçable sans toucher au client.
- Services : `enroler_domicile()` (**précision GPS < 15 m** sinon refus ; zone auto par
  point-dans-polygone ; statut initial Prospect ; hors zone autorisé mais signalé) ;
  `generer_qr` / `attribuer_qr` / `desactiver_qr` ; `demenager()` = **clôt l'ancien domicile et en
  crée un nouveau** (historique GPS conservé).

## 3.3 — `tarification` (FicheTarifaire)
- `FicheTarifaire` : `domicile`, `montant_mensuel` (FCFA), `remise_pct`, `motif`, `auteur`,
  `statut` (en_attente/validée/refusée), `validee_par`, `applicable_a_partir_du` ; **historisée**.
- Services : `proposer_tarif()` → **sous le plancher de la zone (ou hors zone) part en attente de
  l'administrateur**, sinon validé d'emblée ; `valider_fiche` / `refuser_fiche` (motif obligatoire) ;
  `fiche_en_vigueur()` (la plus récente validée déjà applicable — « une seule en vigueur »).
- Chaque proposition/validation/refus est **journalisée** (`audit`, action `modif_tarif`, §11).

## 3.4 — Vérification (le 2026-10-24)
- `pytest` : **64 passed** (zones 5, clients 7, tarification 7, + socle & smoke).
- `ruff check .` : **All checks passed** ; `makemigrations --check` : **No changes detected**.
- HTTP réel : `/` → 200, `/admin/` → 302, `/api/schema/` → 200 (nouveaux modèles chargés dans l'admin).
- Migrations : `zones.0001`, `clients.0001`, `tarification.0001` (+ modèles historiques).

## 3.5 — Écrans back-office (Voie A : templates + HTMX) — consultation livrée le 2026-10-24
Branchés sur les services/modèles (aucune règle métier dans les vues) et servis par Django :
- `/clients/` — **Clients** : répartition par statut (chips), liste (nom, nb domiciles, zone·jours,
  tarif en vigueur, statut global calculé).
- `/clients/<uuid>/` — **Fiche client** : statut global + un bloc par domicile (zone, volume,
  personnes, tarif, QR, précision GPS, position, ouverture).
- `/zones/` — **Zones** : code, nom, jours, prix plancher, nb domiciles / capacité, remplissage, centre, statut.
- `/tarification/` — **Tarification** : fiches, montant vs plancher (rose si sous le plancher), remise,
  auteur, statut, date d'application ; compteur « à valider ».
- `/qr-codes/` — **QR codes** : stock (libres / attribués / désactivés), jeton tronqué, domicile.
- Navigation latérale (`base.html`) activée pour ces entrées ; thème EcoCity (`eco.css`) réutilisé tel quel.
- **Données de démonstration** : commande `python manage.py seed_demo` (4 zones, 8 clients/domiciles
  répartis sur les 6 statuts, QR, fiches validées + en attente ; admin démo `+237600000000` / `ecocity`).
- Vérifié : les 5 routes → **200**, `manage.py check` **0 issue**, `pytest` **64 passed**, `ruff` vert.

## 3.6 — Formulaires interactifs (livrés le 2026-10-24)
- **Zones** : page `/zones/nouvelle/` — **dessin de polygone sur carte** (Leaflet + Leaflet.draw),
  POST du GeoJSON → `creer_zone` ; le **chevauchement** avec une zone active est refusé et affiché.
  **Recherche de quartier par région** : le personnel choisit d'abord une des **10 régions du
  Cameroun** (menu déroulant) — la carte se recentre sur la région — puis saisit le nom du quartier ;
  la recherche (géocodage Nominatim/OSM) est **restreinte à la boîte englobante de la région**
  (`bounded=1`), ce qui lève l'ambiguïté des quartiers homonymes. **Autocomplétion** : pendant la
  frappe (anti-rebond 350 ms, ≥ 3 caractères), une liste de **suggestions** s'affiche sous le champ
  (sélection souris ou flèches ↑/↓ + Entrée) ; au choix, la carte se recentre sur le quartier avant
  le dessin (nécessite internet).
- **Tarification** : actions **HTMX** « Valider » / « Refuser » (motif via `HX-Prompt`) sur la file
  d'attente → `valider_fiche` / `refuser_fiche` ; le fragment de ligne est rafraîchi en place.
- **QR codes** : **génération d'un lot** (`generer_qr`) et **désactivation** (`desactiver_qr`).
- CSRF transmis à HTMX via `hx-headers` sur `<body>`. Acteur courant = `request.user` (repli sur
  l'admin démo tant que l'écran Connexion n'est pas branché) — helper `apps/core/backoffice.py`.
- Vérifié : `pytest` **74 passed** (dont tests de vue valider/refuser, QR, création de zone),
  `ruff` vert, `makemigrations --check` propre ; HTTP réel : `/zones/nouvelle/`→200, file « 2 à valider ».

## 3.7 — Reste (hors critère Étape 3, pour plus tard)
- Endpoints **DRF** pour l'app mobile (l'enrôlement d'un domicile se fait côté app Agent — Étape 5).
- **Gating par rôle** des écrans back-office, à activer avec l'écran **Connexion** (auth web + 2FA).

## Prochaine étape
**Étape 4 — Abonnements, programme de collecte, jours fériés, absences.**
Critère de fin : abonnement (période, tarif figé, contrainte d'exclusion anti-chevauchement) +
génération du programme de collecte + jours fériés (décision manuelle) + absences, services testés.

---

# Étape 4 — Abonnements, programme, jours fériés, absences
**Date : 2026-10-24 · Statut : ✅ Terminée (back-end + services testés ; écrans dédiés à l'Étape 5/8)**

## Objectif
Le cœur métier du cycle de vie : transformer un paiement en période d'abonnement au tarif figé,
puis en **programme de collecte** (2×/semaine sur 30 jours), et savoir **rejouer** les exceptions
(jours fériés, absences) sans effet de bord.

## 4.1 — Modèles ajoutés
- `zones.JourFerie` : date (unique), nom, décision **maintenir / reporter / annuler**, date de report
  (obligatoire si reporter), `prolonger` (si annuler), décidé par/le ; historisé.
- `clients.Absence` : domicile, début, fin, motif, `prolonger`, `nb_collectes_compensees`, saisie par,
  annulée ; historisé.
- `abonnements.Abonnement` : `periode` **DateRangeField semi-ouvert [début, fin)**, `montant`,
  `tarif_mensuel` **figé**, durée (1/3/6 mois), statut ; **ExclusionConstraint** (btree_gist) :
  pas deux abonnements qui se chevauchent pour un domicile (hors annulés) ; historisé.
- `abonnements.Avoir` : crédit client (remboursement prorata, §10) — rattachement paiement en Étape 7.
- `planification.Tournee` : zone + date + n° de voyage (unique), collecteur nullable (affectation Étape 5).
- `planification.CollectePlanifiee` : abonnement, domicile, tournée, **date_effective** + **date_initiale**,
  type (normale/rattrapage/compensation), statut (planifiée / annulée-férié / retirée-absence / effectuée /
  manquée), cause ; unicité (abonnement, date_effective, type).

## 4.2 — Services (couche `planification`, au-dessus du référentiel)
- `abonnements.creer_abonnement` : calcule la période (anticipé → enchaîne sur la fin courante,
  aucun jour perdu ; en retard → lendemain du paiement, grâce non due), **fige le tarif** depuis la
  fiche en vigueur (remise appliquée au montant). Refuse sans tarif validé.
- `planification.generer_programme` : parcourt la période, retient les **jours de la zone**, applique les
  **fériés** (maintenir/reporter/annuler), exclut les **absences**, ajoute les **compensations** en fin de
  période si prolongation. **Idempotent** et sûr en cours de période (ne recrée pas une collecte
  effectuée/manquée). Crée/alimente les tournées du jour.
- `planification.souscrire` : paiement confirmé → crée l'abonnement, passe le domicile **Actif**, génère
  le programme. (Le déclencheur paiement réel arrive à l'Étape 7.)
- `planification.appliquer_decision_jour_ferie` : **rejouable** — régénère depuis la date initiale, donc
  reporter → annuler → maintenir redonne toujours le bon résultat ; journalisé (`decision_ferie`).
- `planification.appliquer_absence` / `annuler_absence` : retire les collectes de la période (statut
  retirée-absence), compense si prolongation, passe le domicile **Absent** si l'absence couvre aujourd'hui ;
  l'annulation restaure collectes et statut ; journalisé (`absence`).

## 4.3 — Vérification (le 2026-10-24)
- `pytest` : **84 passed** (abonnements 5 : période, tarif figé, remise, exclusion, sans-tarif ;
  planification 5 : génération=8 collectes sur 30 j, férié reporter/annuler+rejeu, absence+compensation,
  domicile Absent ; + Étapes 1-3).
- `ruff` vert ; `makemigrations --check` propre ; `manage.py check` 0 problème.
- `seed_demo` enrichi : **3 abonnements, 24 collectes planifiées** + tournées (visibles dans `/admin/`).

## 4.4 — Reste (pour plus tard, hors critère back-end Étape 4)
- Écrans back-office **Tournées** / **Programme** / **Jours fériés** / **Absences** + API DRF (Étape 5/8).
- Ordre de passage (plus proche voisin / OR-Tools) : tâche de la veille 20 h — **Étape 5**.
- Alerte de **capacité** de tournée au superviseur ; `replanifier_zone` (changement de jours d'une zone).

## Prochaine étape
**Étape 5 — App Personnel hors ligne** (tournée du jour, scan QR, géorepérage 50 m, incidents, synchro),
+ écrans live côté back-office (TourneeLive, Décisions).

---

# Étape 5 — App Personnel : back-end terrain du collecteur
**Date : 2026-10-24 · Statut : ⏳ Back-end + services testés — UI mobile Capacitor et écrans live à venir**

## Objectif
Le back-end que l'app Personnel (collecteur) consommera : valider une collecte sur le terrain
avec les garde-fous anti-fraude et la robustesse hors ligne, gérer les incidents et la décision
du superviseur. **Back-end d'abord** ; l'app Capacitor/Ionic et les écrans *live* du back-office
sont la sous-étape suivante.

## 5.1 — `core.geo`
`distance_m` / `distance_points_m` : distance haversine en **mètres** (sans requête DB) pour le
géorepérage. Testé (1° latitude ≈ 111 km, petites distances).

## 5.2 — App `collectes` (modèles)
- `PriseService` : prise de service d'une tournée (km départ/arrivée, photo jauge, **check-list**).
- `Passage` : validation/incident d'une collecte — **identifiant appareil unique** (synchro idempotente),
  horodatage appareil, position, **distance au domicile**, méthode (QR/photo), statut, `suspect`.
- `DecisionAbsence` : décision du superviseur sur « client absent » (comptée effectuée / rattrapage).
- `VidageDecharge` : passage au point de décharge (compte les voyages).

## 5.3 — Services terrain (règles du scénario §6/§10)
- `prendre_service` : un point **rouge** de la check-list **bloque le départ** ; tournée → en cours.
- `ordonner_tournee` : **ordre de passage** par plus proche voisin depuis le dépôt (port itinéraire ;
  tâche de la veille 20 h).
- `valider_passage` / `valider_par_qr` : **géorepérage 50 m** (refus au-delà), **horodatage le jour de
  la tournée** (sinon refus), **idempotence** par identifiant appareil (synchro rejouée = aucun doublon),
  **QR désactivé refusé**, validation par **photo → `suspect`** ; la collecte passe *effectuée*.
- `declarer_incident` : **photo obligatoire** ; « client absent » ouvre une `DecisionAbsence` (superviseur) ;
  accès impossible / refus → collecte *manquée*.
- `decider_absence` : comptée *effectuée* ou **rattrapage** (collecte *manquée* + nouvelle collecte
  `rattrapage` au prochain jour de zone) ; journalisé (`decision_absent`).
- `cloturer_service` : les arrêts **non visités** passent en **manquée** (faute entreprise).
- `enregistrer_vidage`.

## 5.4 — Vérification (le 2026-10-24)
- `pytest` : **101 passed** (collectes 14 : géorepérage accepté/refusé, horodatage hors jour, idempotence,
  QR/QR désactivé, photo suspecte, incident→décision, rattrapage, check-list bloquante, clôture→manquée,
  ordre ; core.geo 3 ; + Étapes 1-4). `ruff` vert ; `makemigrations --check` propre ; `check` 0 problème.

## 5.5 — API DRF + écrans live (livrés le 2026-10-24)
- **Permissions par rôle** (`apps/comptes/permissions.py`) + **handler d'erreurs DRF**
  (`apps/core/api.py`) : les `ErreurMetier` deviennent des réponses `{code, message}` (400/403/404/409).
- **API `/api/v1/`** (sérialiseurs **sans montant** pour le collecteur) :
  `GET ma-tournee/`, `POST passages/` (QR ou id de collecte), `POST incidents/`,
  `POST prise-service/`, `POST cloturer-service/`, `GET decisions-absence/` +
  `POST decisions-absence/<id>/decider/` (superviseur). Exposés dans le schéma OpenAPI.
- **Écrans live back-office** : `/tournees/` (liste + avancement), `/tournees/<id>/` (**TourneeLive** :
  arrêts ordonnés, statuts, progression), `/decisions/` (**file** des « client absent » avec actions
  **HTMX** « comptée effectuée » / « rattrapage »). Navigation activée.
- `seed_demo` : une **tournée avec 1 passage validé** et une **décision en attente** (écrans peuplés).
- Vérifié : `pytest` **108 passed** (API 4, écrans 3, + terrain/étapes précédentes) ; `ruff` vert ;
  `makemigrations --check` propre ; HTTP réel `/tournees/`, `/decisions/` → 200.

## 5.6 — Reste pour clore l'Étape 5 (sous-étape suivante)
- **App Personnel (Capacitor + Ionic React)** : écran « Ma tournée du jour » hors ligne, scan QR, photo
  caméra, file de synchronisation idempotente (en-tête `Idempotency-Key`), carburant/km — c'est le
  **front-end mobile** (dossier `mobile-personnel/`) qui consomme l'API ci-dessus. Framework **figé :
  Ionic + React + Capacitor** (décision d'Étape 0 tranchée le 2026-10-26).
- ~~Affectation collecteur aux tournées (écran superviseur) ; alerte de **capacité** de tournée.~~ → **livré (5.7)**.
- Affectation du **tricycle** : reportée à l'Étape 8 (app `flotte`, pas encore de modèle véhicule).

## 5.7 — Affectation du collecteur + alerte de capacité (livrés le 2026-10-26)
Écrans superviseur dans la stack existante (Voie A, templates + HTMX ; aucune règle métier dans les vues).
- **Services** (`apps/planification/services.py`) :
  - `affecter_collecteur(tournee, collecteur, *, acteur, adresse_ip)` — garde-fous : seul un
    **collecteur actif** est affectable (sinon `ErreurValidation`), **pas sur une tournée clôturée**
    (`ErreurConflit`), et **pas deux zones différentes le même jour** pour un même collecteur
    (`ErreurConflit` ; les voyages multiples d'une même zone/jour restent permis). **Journalisé**
    (`reaffectation`, §11, avec `avant`/`apres`).
  - `retirer_collecteur(...)` — remet la tournée « non affectée » (journalisé).
  - `arrets_actifs(tournee)` + `capacite_depassee(n, cap)` — la **charge** compte les arrêts réels
    (planifiés/effectués/manqués ; hors annulés-férié et retirés-absence) ; `cap = 0` ⇒ non renseignée.
- **Écrans** : `/tournees/` — menu déroulant **« Affecter un collecteur »** par ligne (HTMX, la ligne
  se rafraîchit en place ; `collectes_web:tournee-affecter`), colonne **« Arrêts · charge »** avec
  chip **« capacité dépassée »**, et **bannière d'alerte** en tête quand ≥ 1 tournée dépasse la cible
  de sa zone. `/tournees/<id>/` (**TourneeLive**) — même sélecteur d'affectation (formulaire POST
  classique, retour sur la page avec les messages) + bannière de dépassement.
- **Démo** : `seed_demo` fixe volontairement la **capacité de Z1 (Akwa) à 1** pour que l'alerte soit
  visible d'emblée (les 2 arrêts/jour de Z1 dépassent la cible) ; un collecteur démo
  (`+237600000002`) est affectable dans la liste.
- Vérifié : `pytest` **116 passed** (+8 : affectation/journalisation, refus non-collecteur/désactivé/
  clôturée, conflit multi-zones même jour, retrait, charge/capacité, + test de vue HTMX) ; `ruff` vert ;
  `makemigrations --check` propre ; `manage.py check` 0 problème ; HTTP réel `/tournees/` → 200 (16
  sélecteurs d'affectation, 9 chips « capacité dépassée »), `/tournees/<id>/` → 200.

## 5.8 — Client API TypeScript `@ecocity/api-client` (livré le 2026-10-31)
Client **écrit à la main** (surface réduite : 7 points d'API) plutôt que généré d'OpenAPI, pour
embarquer la logique dont les apps ont besoin :
- **Auth JWT** : `obtenirJetons`, **rafraîchissement transparent une fois sur 401** puis rejeu de la
  requête ; `restaurer()` réinjecte des jetons persistés sans redéclencher la persistance.
- Appels **collecteur** (`maTournee`, `validerPassage`, `declarerIncident`, `prendreService`,
  `cloturerService`) et **superviseur** (`decisionsAbsence`, `deciderAbsence`) ; en-tête
  `Idempotency-Key` sur les écritures ; **typage métier sans montant** (§2, calqué sur les serializers).
- Erreurs : `ApiError` (`{code, message}` + statut, `estDefinitive`/`estAuth`) et `ErreurReseau`
  (pas de réponse → hors ligne, **rejouable**) ; `nouvelIdentifiant()` (UUID v4) pour l'idempotence.
- Vérifié : **10 tests vitest** (auth, refresh+rejeu, restauration, erreurs, idempotence, UUID), `tsc` propre.

## 5.9 — Activateurs back-end pour les apps Capacitor (livré le 2026-10-31)
- **Jeton JWT enrichi** (`apps/comptes/api.py`) : `ObtenirJetonView` ajoute `role`, `nom`,
  `peut_voir_montants` aux claims → l'app route collecteur/superviseur **sans appel supplémentaire**
  (l'autorisation réelle reste vérifiée par les permissions DRF). 2 tests.
- **CORS** (`django-cors-headers`) : middleware ajouté, **ouvert en dev** (Vite sur un autre port /
  WebView Capacitor), origines par variable d'environnement en staging/prod.
- `seed_demo` : **mot de passe « ecocity »** donné au collecteur démo (`+237600000002`) pour la connexion.
- Vérifié : **118 tests** (116 + 2), `ruff` vert, `makemigrations --check` propre, `manage.py check` 0 souci ;
  **HTTP réel** : `POST /api/v1/auth/token/` → 200 (claim `role=collecteur`, en-tête
  `access-control-allow-origin`), `GET /api/v1/ma-tournee/` → 200.

## 5.10 — App Personnel mobile (Ionic + React + Capacitor) (livré le 2026-10-31)
Dossier `mobile-personnel/` (Vite + React 18 + `@ionic/react` + Capacitor 6), consomme la **source TS**
du client API via un alias Vite. Aucune règle métier dans l'UI : les écrans appellent le client/la file.
- **Connexion** : téléphone + mot de passe → JWT ; jetons **persistés en Preferences**, restaurés au
  démarrage, rafraîchis en transparence. Thème EcoCity sombre.
- **Ma tournée du jour** : arrêts ordonnés **sans montants** (§2), **cache hors ligne** (dernière tournée
  reservie sans réseau), tirer-pour-rafraîchir.
- **Terrain** : prise de service (**check-list bloquante** + km), validation d'un arrêt par **scan QR**
  (MLKit, **repli saisie manuelle du jeton** hors natif), par **photo**, ou **incident** (photo
  obligatoire, motif) ; position **Geolocation** pour le géorepérage 50 m côté serveur ; clôture (km).
- **File de synchro hors ligne idempotente** (`syncQueue`) : chaque écriture est enfilée avec un
  `identifiant` stable, **persistée**, rejouée **dans l'ordre** au retour du réseau (listener `Network`) ;
  succès → sort de la file, `ErreurReseau`/5xx → on s'arrête et on garde l'ordre, rejet 4xx → **échec**
  visible puis on continue. Statuts optimistes par arrêt (« en file » / « échec ») + **bannière de synchro**.
- Vérifié : **11 tests vitest** (décodage claims, cache tournée, 6 cas de la file : succès/hors
  ligne/échec/ordre/persistance/abandon), **`tsc` propre**, **`vite build` OK**.
- **Reporté** (hors Étape 5) : écrans **superviseur** (file de décisions) et **agent** dans la même app ;
  upload des photos vers MinIO/S3 (actuellement data URL en base) — à l'Étape 7/9.

## Prochaine étape
**Étape 6 — Pilote sur une zone** : jeu de données réaliste sur une zone, parcours de bout en bout
(enrôlement → abonnement → programme → tournée terrain → décisions), observations avant l'argent réel.

---

# Étape 6 — Pilote sur une zone
**Date : 2026-10-31 · Statut : ✅ Logiciel du pilote livré (la collecte réelle sur 4 semaines reste opérationnelle)**

## Objectif
Le pilote mesure le **nombre réel de foyers/jour (N)** et valide la chaîne terrain **avant l'argent
réel** (porte de sortie : N mesuré, taux de réalisation ≥ 98 %, aucune perte de passage hors ligne).
L'étape est en grande partie **opérationnelle** (déploiement réel + 4 semaines de collecte) ; on a
livré ici **le logiciel manquant dont le pilote dépend**, et de quoi le dérouler/mesurer en local.

## 6.1 — App `paiements` : espèces + reçu numéroté (le « carburant » du pilote)
- `Paiement` (client, domicile, abonnement, montant, moyen, statut, `numero_recu`, `encaisse_par`) ;
  prêt pour le Mobile Money (Étape 7). **Reçu numéroté par séquence PostgreSQL** (`paiement_recu_seq`,
  migration 0002 — gapless-monotone, indépendant des transactions ; format `ESP-000001`).
- `encaisser_especes` : réservé au **superviseur/admin** (`ErreurAutorisation` sinon), déclenche
  `souscrire` (abonnement au tarif figé + programme + domicile Actif), **garde-fou** si le montant saisi
  diffère du dû, **journalisé** (`paiement_especes`, §11). 6 tests.

## 6.2 — Écran back-office paiement espèces (Voie A)
- `/paiements/` : formulaire d'encaissement (domicile + durée) → service, **liste** des paiements,
  **reçu imprimable** (`/paiements/<id>/recu/`). Lien de nav « Paiements » activé. 2 tests de vue.

## 6.3 — Indicateurs du pilote (app `pilote`, lecture seule)
- `indicateurs_pilote(debut, fin, zone)` : **taux de réalisation** (porte ≥ 98 %), **N foyers/jour**,
  km (prises de service), voyages à la décharge, **part de validations photo** + passages suspects ;
  `par_semaine` découpe la période en semaines (« mesurer chaque semaine », §5).
- Écran `/pilote/` : filtre période/zone, KPIs, tableau hebdomadaire. 3 tests.
- **Limite documentée** : les passages **rejetés par géorepérage** ne sont pas persistés (refus avant
  création du `Passage`) → on expose les **suspects** (validations photo) comme proxy anti-fraude.

## 6.4 — Simulation `seed_pilote` + déploiement & sauvegardes
- **`manage.py seed_pilote`** : zone dense (36 domiciles + QR, aire hors zones de démo), encaissements
  espèces **antidatés** (4 semaines), **férié reporté + absence réelle**, puis collecte via les **vrais
  services terrain** (prise de service, validation géorepérée, vidages, clôture). Non destructif
  (s'arrête si la zone pilote existe). Vérifié en live : **280 passages validés, 6 manqués** (~97,9 %),
  `/pilote/?zone=ZP` peuplé. 2 tests.
- **Déploiement** : `infra/docker-compose.prod.yml` (gunicorn + **Caddy TLS** + workers/beat, settings
  prod, pas de bind-mount, redémarrage auto), `.env.prod.example`, `CSRF_TRUSTED_ORIGINS` (env).
- **Sauvegardes testées** : `infra/scripts/backup.sh` (pg_dump gzip + rétention) et `restore.sh`
  (restauration), runbook **`infra/DEPLOIEMENT.md`** (bring-up, migrate/collectstatic, cron de
  sauvegarde, **test de restauration**, rollback, note **PITR pgBackRest/WAL-G**).

## 6.5 — Vérification (le 2026-10-31)
- `pytest` : **131 passed** (116 → +2 auth, +8 paiements, +3 pilote, +2 seed_pilote). `ruff` vert ;
  `makemigrations --check` propre. HTTP réel : `/paiements/` et `/pilote/` → 200.
- Correctif au passage : l'app Personnel envoyait de mauvaises valeurs de motif d'incident
  (alignées désormais sur `StatutPassage` : `client_absent`/`acces_impossible`/`refus`).

## Reste (hors logiciel, pour le pilote réel)
- Déploiement effectif sur la machine, enrôlement de la vraie zone (QR physiques), 4 semaines de
  collecte, mesures hebdomadaires sur `/pilote/`, corrections selon retours terrain.
- `litres` de carburant non modélisés (seul le km l'est) ; passages rejetés par géorepérage non
  persistés — à ajouter si le pilote en a besoin.

## Prochaine étape
**Étape 7 — Paiements CamPay, relances et app client** : chaque paiement Mobile Money crédité
**exactement une fois** (webhook idempotent), relances, et app Client (Capacitor) — après la porte du pilote.

---

# Étape 7 — Paiements CamPay, relances et app client
**Date : 2026-10-31 · Statut : ⏳ En cours — cœur back-end paiement livré (crédit idempotent, webhook, réconciliation)**

## Objectif
Invariant : **chaque paiement Mobile Money est crédité exactement une fois**, même si le webhook
arrive en double, en retard ou jamais. Tout passe d'abord sur l'**environnement démo CamPay**.

## 7.1 — Cœur Mobile Money : crédit idempotent (livré le 2026-10-31)
- `Paiement` étendu : `reference_interne` (**préfixe + ULID**, unique ; sert d'`external_reference`
  au fournisseur), `operateur`, `origine` (superviseur / bouton / scan QR), `payeur` ;
  **`EvenementWebhook`** unique `(fournisseur, identifiant)`.
- `montant_du` : **calculé côté serveur** (§5) = fiche × durée − remise − avoirs, jamais négatif.
- `initier_paiement_mobile` : crée le paiement **en attente**, appelle le port `collecter`,
  **ne souscrit pas encore**. `crediter_paiement` : `select_for_update`, **no-op si déjà confirmé**
  (rejeu ⇒ un seul abonnement), **écart de montant → `ErreurConflit`** sans créditer, succès tardif
  crédité, avoirs consommés. 6 tests.

## 7.2 — Adaptateur CamPay + simulateur confirmable + garde-fou (livré le 2026-10-31)
- Port `PasserellePaiement` enrichi (`lien_paiement`, `verifier_webhook`). **AdaptateurCamPay**
  (httpx, jeton en cache Redis ~50 min) : `collect`, `transaction` status, **vérif JWT HS256** du
  webhook ; transport injectable (tests mockés httpx).
- `SimulateurPaiement` rendu **confirmable** (`confirmer()`, statut relu) pour dérouler le flux en dev.
- Réglages `CAMPAY_*` (démo par défaut) ; prod bascule `INTEGRATIONS[paiement]` vers l'adaptateur.
- **Garde-fou** (`checks.py`, via `apps.ready`) : démarrage **prod refusé** si l'URL CamPay démo reste. 12 tests.

## 7.3 — Webhook + réconciliation Celery (livré le 2026-10-31)
- `POST /api/v1/paiements/webhook/campay/` : vérifie la signature, enregistre l'événement **brut**
  (unique), répond **200**, enfile une tâche. `traiter_evenement` **relit le statut chez le
  fournisseur** (jamais le corps) puis crédite ⇒ **webhook rejoué 3× = un seul abonnement**.
- `reconcilier_en_attente` (**5 min**) : crédite les réussites, bascule en **échec à 15 min**,
  crédite les **succès tardifs** (même après échec) + alerte superviseur ; **rapprochement nocturne 3 h**
  (liste des écarts). Écart de montant signalé, jamais crédité. Beat schedule câblé. 5 tests.

## 7.4 — API client (QR-resolve, renouvellement) + relances (livré le 2026-10-31)
- **7.4a** — `POST /api/v1/moi/qr/resoudre/` (rôle client ; lien compte↔client par téléphone) :
  résout un QR scanné vers un domicile du compte + montants de renouvellement. **Anti-énumération**
  (réponse 404 identique : QR inconnu / libre / désactivé / d'un autre client), **limite ~10/min**. 4 tests.
- **7.4b** — API `/api/v1/moi/` : mes **domiciles** (statut + fin d'abonnement), **programme** d'un
  domicile, **historique** des paiements, **renouveler** (initie un paiement Mobile Money 1/3/6 mois,
  opérateur mtn/orange, **montant calculé serveur**, ne souscrit qu'au crédit), **statut** d'un paiement
  (écran d'attente). Isolation stricte (domicile d'autrui → 404). 4 tests.
- **7.4c** — **Relances** : modèle `Relance` **unique par (abonnement, type)** ; `traiter_relances`
  envoie **J-5/J-2/J0** avant expiration + **avis de suspension** après la grâce (3 j) si rien ne couvre
  le domicile ; envoi best-effort (push+e-mail ; SMS pour la suspension). Tâche Celery quotidienne (8 h) +
  beat. **Adaptateur e-mail Django** (compatible django-anymail) branché en prod. 4 tests.

## 7.6 — Écrans back-office paiements (livré le 2026-11-01)
- **7.6a** — `/paiements/` enrichi : **filtres** (moyen, statut, opérateur, recherche), **solde par
  opérateur** Mobile Money + espèces (KPIs, paiements confirmés) ; **détail** `/paiements/<id>/`
  (références interne/fournisseur, abonnement, **table des événements webhook**). 2 tests.
- **7.6b** — **Relances/reconquête** `/relances/` : sélecteur `suivi_relance` classe les domiciles
  (« à relancer » : expire ≤ 5 j ou lapsé < 14 j ; « à reconquérir » : lapsé > 14 j). **Rapport
  d'écarts** `/paiements/ecarts/` (statut local ↔ fournisseur par jour ; `ecarts_du_jour` extrait de
  `rapprochement_nocturne`, lecture seule). 3 tests.

## 7.7 — App Client (Ionic + React + Capacitor) (livré le 2026-11-01)
- **7.7a** — `@ecocity/api-client` étendu : `resoudreQr`, `mesDomiciles`, `programmeDomicile`,
  `historiquePaiements`, `statutPaiement`, `renouveler` (+ types). 12 tests vitest.
- **7.7b** — `mobile-client/` (Vite + React 18 + `@ionic/react` + Capacitor 6, consomme la source
  TS du client API) : **connexion** JWT (jetons persistés) ; **accueil « mes domiciles »** (statut +
  fin d'abonnement + montants) ; **programme** (modal) ; **renouvellement** (durée 1/3/6 → opérateur
  MTN/Orange → **attente** par sondage du statut → **confirmation**) ; **scan QR** (résolution →
  renouvellement) ; **historique** ; **profil**. Navigation par onglets. `domicile_resume` renvoie
  désormais les montants (+ type). `tsc` + `vite build` OK, 2 tests vitest.

## 7.8 — Reste (hors code, exploitation)
- **Vrais fournisseurs SMS / FCM** : adaptateurs à brancher dès qu'un compte existe (simulateurs d'ici là).
- **Porte de sortie** : 100 % des paiements réconciliés sur 2 semaines en production (opérationnel).

## 7.9 — Vérification (le 2026-11-01)
- Back-end `pytest` : **165 passed** (+40 à l'Étape 7). `ruff` vert ; `makemigrations --check` propre ;
  `manage.py check` 0 souci. Front : `@ecocity/api-client` 12 tests + tsc ; `mobile-client` tsc +
  `vite build` + 2 tests. Les deux apps mobiles (Personnel, Client) consomment le même client API.

## Prochaine étape
**Étape 8 — Flotte, réclamations, rapports & tableaux de bord** (tricycles/carburant/maintenance,
contestations sous 48 h, exports, indicateurs & rentabilité).

---

# Étape 8 — Flotte, réclamations, rapports & tableaux de bord
**Date : 2026-11-01 · Statut : ✅ Terminée (code) — « marges validées sur un mois réel » à l'exploitation**

## Objectif
L'administrateur voit chaque matin quelle zone / quel tricycle gagne ou perd de l'argent :
flotte suivie au coût réel, réclamations traitées, agrégats nocturnes, tableaux de bord & exports.

## 8.1 — Flotte (livré le 2026-11-01)
App `flotte` : `Tricycle` (zone principale, km, amortissement), `PleinCarburant`, `PlanMaintenance`
(seuils km/jours), `Maintenance`, `Panne` ; FK `tricycle` sur `Tournee`. Services : `affecter_tricycle`
(mêmes garde-fous que le collecteur, journalisé), `enregistrer_plein`/`maintenance` (maj km, remet
disponible), `declarer_panne` en tournée → **réaffectation** d'un tricycle de secours sinon **report
au prochain dimanche**, `maintenances_dues` (alerte 7 h). 8 tests.

## 8.2 — Réclamations (livré le 2026-11-01)
App `reclamations` : contestation **sous 24 h**, échéance de décision **48 h**, acceptation →
**avoir au prorata** (montant abonnement ÷ collectes réelles). Endpoint client
`/api/v1/moi/reclamations/` (cadré au compte). 4 tests.

## 8.3 — Rapports / agrégats (livré le 2026-11-01)
App `rapports` : `FaitTourneeJour`/`FaitZoneJour`/`FaitZoneMois`/`FaitCollecteurMois`/`FaitTricycleMois`.
`calculer_faits_jour`/`mois` idempotents : **revenu reconnu par collecte**, **imputation**
carburant+maintenance+amortissement+salaire (charges du tricycle/collecteur réparties entre ses
tournées du jour), marge signée, coût/km et conso/100. Tâche Celery 2 h + beat. 3 tests.

## 8.4 — Exports + décision marge (livré le 2026-11-01)
Exports **Excel (openpyxl)** et **PDF (fpdf2** — choisi au lieu de WeasyPrint pour éviter les
dépendances système lourdes sur cet environnement proxy ; même livrable). Tâche d'export + tâche
mensuelle `decision_marge_negative_mensuelle` (zones en perte 2 mois de suite → alerte) + beat. 3 tests.

## 8.5 — Back-office (livré le 2026-11-01)
- **Tableau de bord du jour** (live) : tournées + avancement, incidents/décisions, tricycles en panne,
  encaissé du jour (remplace l'écran statique).
- **Rentabilité** `/rentabilite/` : réalisation, revenu, coûts, coût/collecte, marge par zone, impayés,
  réclamations ouvertes (§9).
- **Flotte** `/flotte/` : fiches tricycles (coût/km, conso/100, pannes). **Réclamations** `/reclamations/` :
  file à trancher + décision. **Rapports** `/rapports/` : téléchargement Excel/PDF.
- 6 tests de vue (+ smoke mis à jour).

## 8.6 — Vérification (le 2026-11-01)
- `pytest` : **189 passed** (+29 à l'Étape 8). `ruff` vert ; `makemigrations --check` propre ;
  `manage.py check` 0 souci. HTTP réel : `/`, `/rentabilite/`, `/flotte/`, `/reclamations/`, `/rapports/` → 200.
- `openpyxl` + `fpdf2` ajoutés à `pyproject` (image reconstruite).

## 8.7 — Reste (hors code, exploitation)
- **Porte de sortie** : marges validées sur **un mois réel**, cohérentes avec la comptabilité.
- `seed_demo` n'alimente pas encore la flotte/les faits (possibilité : étendre pour une démo complète).

# Étape 9 — Optimisation & ouverture aux clients

## 9.1 — Enrôlement d'un domicile & inscription prospect (livré le 2026-11-05)
- **Agent** : endpoint `POST /api/v1/agent/enroler/` (`EstAgent`) → `enroler_domicile` (GPS < 15 m)
  + attribution QR + proposition de tarif. Écran d'enrôlement dans l'app Personnel (capture GPS,
  routage selon le rôle → `/enroler`).
- **Public** : page `/rejoindre/` (« Je veux m'abonner ») → `inscrire_prospect` crée un
  client + domicile **Prospect** (position approximative, `precision_gps=None`) ; un agent confirme
  sur place. L'invariant « le collecteur ne voit jamais les montants » est préservé.

## 9.2 — Signalement d'absence par le client (livré le 2026-11-08)
- **Client** : `GET/POST /api/v1/moi/absences/` (`EstClient`) → `signaler_absence` crée une
  `Absence` **non confirmée** (`confirmee=False`) sur un domicile du compte. Un compte ne peut
  signaler que pour **ses** domiciles (404 sinon).
- **Back-office** : écran **Absences** (rubrique Clients) — file des signalements à traiter +
  absences déjà appliquées. *Appliquer* → `appliquer_absence` (retire les collectes de la période
  des tournées, compense si prolongation) puis passe `confirmee=True` ; *Annuler/Rejeter* →
  `annuler_absence` (restaure les collectes et le statut). Chaque décision est journalisée.
- Champ `Absence.confirmee` + migration `0003`. 5 tests (signalement, isolation par compte,
  appliquer, annuler, rendu écran).
- **App Client (Ionic)** : méthodes `signalerAbsence`/`mesAbsences` du client partagé (+2 tests),
  `AbsenceModal` (dates + motif) sur chaque domicile de l'accueil, et suivi « Mes absences
  signalées » (en attente / appliquée) dans le Profil.

## 9.3 — Remises multi-mois & parrainage (livré le 2026-11-05)
- **Remises durée** `REMISES_DUREE = {1:0, 3:5, 6:10}` : cumulées à la remise de la fiche dans
  `montant_theorique(fiche, duree_mois)` ; `creer_abonnement` et `montant_du` s'appuient dessus.
- **Parrainage** : à la **première** souscription d'un filleul, un avoir d'un mois est crédité au
  parrain (`_recompenser_parrain`).

## 9.4 — Vérification (le 2026-11-08)
- `pytest` : **206 passed** (+5 à la 9.2). `ruff` vert ; `makemigrations --check` propre.

## 9.5 — Ordre de passage v2 (livré le 2026-11-08)
- **Algorithme** (`apps/integrations/itineraire.py`) : amorce **plus proche voisin** puis
  amélioration **2-opt** (défait les croisements tant que le trajet raccourcit), sur distances
  **haversine** (mètres) au lieu d'euclidiennes en degrés. Python pur, aucun service externe.
  2-opt est **jamais pire** que le plus proche voisin (propriété testée) et quasi optimal sur
  une zone. Adaptateur `ItineraireDeuxOpt` branché derrière le port `itineraire`
  (`settings.INTEGRATIONS`) ; la fonction de distance est **injectable** — un futur adaptateur
  **OSRM** fournira les distances routières réelles sans toucher aux algorithmes.
- **Déclenchement** : service `ordonner_tournees_du_jour` (dépôt = centroïde de la zone, faute de
  garage modélisé) → commande `manage.py ordonner_tournees [--jour]` + tâche Celery
  `ordonner_tournees_du_lendemain` planifiée **la veille à 20 h**. Le rapport donne le gain (m)
  v2 vs plus proche voisin par tournée.
- 8 tests (haversine, 2-opt défait un croisement, jamais pire que NN, déterminisme, cas limites,
  câblage, service du jour, tâche). Suite : **213 passed**.

## 9.6 — Version-gating des apps mobiles (livré le 2026-11-09)
- **Serveur autorité** : endpoint public `GET /api/v1/app/version/` (params `app`, `plateforme`,
  `version` — ou en-têtes `X-App-Id/-Plateforme/-Version`). Logique pure
  (`apps/core/versions.py`) : `obligatoire` si version installée illisible ou < **minimale**
  (blocage dur), `recommandee` si < **recommandée** (bandeau souple), `a_jour` sinon. Réponse
  avec `message` + `url_maj` (store par plateforme). Config `settings.APPS_MOBILES` surchargée
  par variables d'env : **relever le plancher coupe une version boguée sans republier l'app**.
- **Apps (Ionic)** : client partagé `verifierVersion` (public, +1 test). Composant `VersionGate`
  (dans les deux apps) interrogé au démarrage — écran bloquant si `obligatoire`, bandeau fermable
  si `recommandee`, **fail-open** si le serveur est injoignable (ne jamais bloquer sur panne
  réseau). Plateforme via `Capacitor.getPlatform()`, version via `App.getInfo()`.
- 8 tests back-end (parsing semver, seuils, endpoint, en-têtes, app/plateforme invalides).
  Suite : **222 passed** · typecheck des deux apps vert.
- **OTA (mise à jour du bundle web à chaud)** : le même endpoint est le point d'extension naturel
  (ajouter un descripteur `bundle` : version + URL + obligatoire) ; la pose du bundle nécessite un
  plugin de *live update* Capacitor + un hébergement — à brancher avec l'infra de distribution.

## 9.7 — Purge des photos après rétention (livré le 2026-11-09)
- **Principe** : les photos de terrain sont des **clés d'objets** (bucket MinIO/S3). Passé
  `settings.RETENTION_PHOTOS_MOIS` (défaut **12**, env `RETENTION_PHOTOS_MOIS`), on **supprime le
  fichier** du stockage (`default_storage.delete`, compatible FS/S3) et on **vide la clé** en base :
  les chiffres et l'audit du passage restent, l'image (donnée personnelle) disparaît.
  `Domicile.photo_entree` n'est **pas** purgée (donnée de référence, aide à localiser la maison).
- **Service** `apps/collectes/retention.py::purger_photos(avant=None, dry_run=False)` : rejouable et
  idempotent (clé vidée → ligne non resélectionnée) ; couvre `Passage.photo` et
  `PriseService.photo_jauge`. Retourne un récap chiffré.
- **Déclenchement** : commande `manage.py purger_photos [--mois|--avant|--dry-run]` + tâche Celery
  `purger_photos_expirees` planifiée **chaque dimanche à 3 h 30**.
- 4 tests (purge l'ancienne/garde la récente, dry-run, idempotence, seuil explicite). Suite : **226 passed**.

## 9.8 — Carte interactive de tournée (app Personnel) (livré le 2026-11-14)
- **But** : rendre « Ma tournée » cartographique. Le collecteur voit **tous ses clients** à leur
  **position fixe** sur une **carte réelle** et **sa propre position GPS en direct**, et choisit
  l'arrêt à collecter **en tapant** un marqueur.
- **Pile carto** : **Leaflet 1.9 + react-leaflet 4** sur tuiles **OpenStreetMap** (carte réelle,
  **sans clé API**, cohérent avec le back-office qui utilise déjà Leaflet). CSS importé dans
  `main.tsx`. Marqueurs = `CircleMarker` (pas d'images d'icône → pas de souci de bundling).
- **Couleurs** (`src/data/carte.ts`, pur & testé) : **rouge = à collecter**, **vert = collecté**,
  **orange = en file de synchro** (le statut local optimiste prime sur le statut serveur), gris =
  manqué. Marqueur collecteur = **point bleu** + halo de précision GPS.
- **GPS live** : `src/native/geo.ts::suivrePosition()` encapsule `Geolocation.watchPosition`
  (haute précision) avec fonction d'arrêt ; la page l'active au montage, le libère au démontage.
- **Interaction** : tap sur un marqueur planifié → ouvre l'`ArretModal` **seulement si le service
  est pris** (sinon invite « Prends d'abord le service »), via `tourneeParArret`. La vue
  s'auto-ajuste (`fitBounds`) sur l'ensemble arrêts + collecteur. Carte au-dessus de la liste,
  conservée comme repli.
- **Natif Android** : permissions ajoutées au `AndroidManifest.xml` de l'app —
  `ACCESS_FINE/COARSE_LOCATION` (le plugin Geolocation ne les déclare pas) et `CAMERA`
  (scan MLKit + photo). Overlay **debug** `usesCleartextTraffic` pour joindre le back-end de dev.
- **Tests** : `src/data/carte.test.ts` (7 cas couleurs/sélection). Front **18 tests** verts,
  `tsc --noEmit` + `vite build` OK.
- **Données de démo** : la tournée du jour dépend du calendrier de zone ; pour un test immédiat,
  4 domiciles de test ont été enrôlés dans **Z3 Deido** (jours `[2,5]`, collecte le samedi), abonnés
  avec effet rétroactif (tarif applicable au 1er) et la tournée du jour affectée au collecteur démo.

## 9.9 — Carte de tournée hors-ligne (tuiles embarquées) (en cours, 2026-11-14)
- **But** : fond de carte utilisable **sans réseau**. Rappel : *collecter* hors-ligne marche
  déjà (cache tournée `data/tournee.ts` + file de synchro idempotente `data/syncQueue.ts` + GPS) ;
  seules les **tuiles** venaient du réseau.
- **Approche retenue** (choix utilisateur) : **tuiles OSM embarquées** dans l'app pour les 8 zones
  de service (zoom 12-16), dédupliquées. `CarteTournee` superpose 2 couches : fond **OSM en ligne**
  (repli quand réseau) + **tuiles locales `tiles/{z}/{x}/{y}.png`** par-dessus (servies hors-ligne) ;
  `maxNativeZoom=16` (agrandissement au-delà), pixel transparent pour les tuiles absentes.
- **Génération** : `mobile-personnel/scripts/tuiles_zones.py` (liste z/x/y depuis les emprises des
  zones) + `scripts/telecharger-tuiles.sh` (curl idempotent, espacé). ~251 tuiles ≈ 5-7 Mo.
- **Limite rencontrée (machine de dev)** : l'antivirus **AVG intercepte le TLS** (`SSLKEYLOGFILE=
  \\.\avgMonFltProxy\…`) → les requêtes HTTPS rapprochées sont lentes/échouent, et le volume a
  déclenché l'**anti-abus d'OSM** (throttle ~450 o/s). Le peuplement de `public/tiles/` se fait
  donc **doucement, en plusieurs passes**. APK buildé avec les tuiles déjà obtenues ; en ligne la
  carte reste complète. **À finir** : compléter les 251 tuiles puis rebuild.
- ⚠️ **Prod** : le téléchargement en masse de tuiles OSM publiques dépasse leur politique. Pour un
  déploiement réel : héberger ses tuiles ou utiliser du vectoriel **PMTiles**, et régénérer le dossier.

## 9.10 — Auto-inscription client + notification des administrateurs (livré le 2026-11-14)
- **But** : un client **crée son compte depuis l'app** ; chaque inscription **notifie les
  administrateurs** (notification système back-office + push/e-mail).
- **Back-end** : `clients.services.inscrire_compte_client` (transaction) = crée le compte
  (`Utilisateur` rôle *client*, mot de passe ≥6, refus si téléphone déjà pris) **et** un domicile
  **Prospect** (réutilise `inscrire_prospect`) ; puis `notifications.services.notifier_administrateurs`.
  Événement `Evenement.PROSPECT_INSCRIT`. Endpoint **public throttlé** `POST /api/v1/moi/inscription/`
  (`AllowAny`, 5/min/IP). L'app enchaîne `obtenirJetons` pour la connexion immédiate.
- **Notification** : nouveau modèle `NotificationInterne` (cloche back-office, indépendante des
  canaux) + `notifier_administrateurs` qui, pour chaque admin, crée la notif interne **et** tente
  push + e-mail via `notifier()` (simulés en dev, réels une fois appareils/e-mails en place).
- **Back-office** : context processor `cloche` (compteur non-lues sur chaque page), **badge sur la
  cloche** de `base.html`, page `/notifications/` (liste + marquer lu / tout lu), namespace
  `notifications_web`.
- **App-client (TS)** : `EcoCityClient.inscrire()` (public) + types `Inscription*`.
- **Tests** : 4 cas (`apps/clients/tests/test_inscription.py` : création+notif, doublon refusé,
  mot de passe faible, champs requis ; fixture vide-cache pour le throttle). **230 tests back-end**,
  ruff + `makemigrations --check` OK. api-client 16 tests.

## 9.11 — Refonte visuelle des apps mobiles (livré le 2026-11-14)
- Couche de marque `src/theme/ecocity.css` (identique dans les 2 apps) : dégradé braise→orange,
  halos de fond (`.eco-bg`), bloc héro (`.eco-hero`/`.eco-logo`/`.eco-title`), champs arrondis
  (`.eco-field`), CTA en dégradé (`.eco-cta`), onglets accentués.
- **App Client** : écrans **Connexion** et **Inscription** refondus (hero, carte-épingle Leaflet,
  bouton « Utiliser ma position » via `@capacitor/geolocation`), lien de bascule connexion↔inscription.
  Permission `ACCESS_FINE/COARSE_LOCATION` ajoutée au manifest.
- **App Personnel** : écran **Connexion** refondu sur la même charte.
- **Identité visuelle** (logos `backend/static/assets/`) : **icône d'app** + **splash de lancement**
  générés depuis `emblem.png` (composés en 1024/2732 sur fond de marque via Pillow, puis
  `@capacitor/assets generate --android` → icônes adaptatives + splash clair/sombre, 100 ressources
  par app) ; **présentation** = `logo_full.png` dans le hero de connexion (et `emblem.png` à l'inscription).
  Script de composition : `scratchpad/compose_assets.py` (fond `#0B090C` + halo braise).
- **Finition (harmonisation complète)** : polices **Sora** (titres) + **Inter** (texte) embarquées
  (`public/fonts/`, `@font-face`) ; **thème Ionic global** dans `ecocity.css` (fond de marque sur
  `ion-content`, toolbars sombres, cartes arrondies/ombrées, `ion-card-subtitle` en braise majuscule,
  badges en pilule, boutons sans MAJ forcées, items). Tous les écrans (Accueil/domiciles, Paiements,
  Profil avec avatar initiales, Ma tournée, modals) héritent de la charte. 
- Vérif : `tsc` + `vite build` OK sur les 2 apps ; client 2 tests, personnel 18 tests.

## 9.12 — Formulaires intelligents des apps mobiles (livré le 2026-11-14)
- **Champ mot de passe** (`ChampMotDePasse`) : bascule **afficher/masquer** (œil), `autocomplete`
  adapté (connexion/inscription).
- **Champ téléphone** (`ChampTelephone`) : **sélecteur de pays** (drapeau + indicatif, 16 pays
  africains, **Cameroun +237 par défaut**) + numéro local. L'utilisateur **ne tape plus l'indicatif** ;
  le composant **compose l'E.164** (`composerE164`), retire les `0` initiaux (`normaliserLocal`).
  Helpers purs dans `src/data/telephone.ts` (testés).
- **Messages d'erreur logiques** : validation côté client avant envoi (nom/numéro/mot de passe/épingle
  manquants), messages réseau/401 clairs ; les messages serveur (`ErreurValidation`) restent affichés.
- Branché sur **Connexion (Client + Personnel)** et **Inscription (Client)**.
- Tests : `src/data/telephone.test.ts` (7 cas) dans les 2 apps → **client 9**, **personnel 25**. `tsc`+build OK.

## 9.13 — Notifications push FCM (infrastructure, 2026-11-15)
- **But** : push réels aux **clients** (rappels de réabonnement, changements) et au **personnel**.
  Les événements existaient déjà (`notifier` push+e-mail ; relances J-5/J-2/J0 + suspension) ;
  manquaient l'enregistrement du jeton et l'adaptateur réel.
- **Back-end** : `comptes.services.enregistrer_appareil` (upsert `Appareil`, **un seul actif par
  utilisateur**, idempotent) + endpoint `POST /api/v1/appareils/` (authentifié). **Adaptateur FCM
  réel** `apps/integrations/adaptateurs/fcm.py` (HTTP v1, compte de service google-auth), branché en
  **prod** via `INTEGRATIONS["push"]` + `FCM_PROJECT_ID`/`FCM_CREDENTIALS_FILE|JSON`. Dép. ajoutée :
  `google-auth`. Migration de données `0003` : gabarits push+e-mail (relance_j5/j2/j0/suspension,
  prospect_inscrit). 6 tests appareils.
- **Apps (TS)** : `@capacitor/push-notifications` installé ; `src/native/push.ts::initialiserPush`
  (permission → register → envoie le jeton via `enregistrerAppareil`), appelé depuis `AuthContext`
  une fois connecté. `EcoCityClient.enregistrerAppareil`.
- **Reste (ports hors code — action utilisateur Firebase)** : créer le projet Firebase, 2 apps Android
  (`cm.ecocity.client`, `cm.ecocity.personnel`) → `google-services.json` dans chaque `android/app/` ;
  clé de **compte de service** pour le back-end. Puis : wiring gradle google-services + rebuild APK,
  `INTEGRATIONS["push"]`=FCM en dev pour tester, rebuild image (google-auth). **Déclencheur
  « changement de programme » → personnel** (`tournee_modifiee` sur réaffectation) : à ajouter.

## 9.14 — QR client : affichage offline, PDF individuel et planche de zone (livré le 2026-11-17)
- **Principe clé** : le QR demandé = le **jeton `QrCode` du domicile qui existe déjà** — même
  jeton pour le collecteur (confirmer la collecte, géorepérage) et le client (réabonnement). On
  ne fait qu'exposer/rendre ce jeton ; aucune donnée perso dans le QR.
- **Socle back-end** `apps/clients/qrpdf.py` (**segno** PNG + **fpdf2**) : `qr_du_domicile`
  (attribue un QR si absent, idempotent), `pdf_qr_domicile` (fiche A4 : gros QR + infos), `pdf_qr_zone`
  (**planche 3×3 = 9 QR/page**, centrés, nom/tél/repère/zone sous chaque QR ; multi-pages). Garde-fou
  latin-1 (`_safe` translittère —, …, guillemets).
- **API client** : `domicile_resume` expose `qr_jeton` (lecture seule, sans créer) pour l'**affichage
  hors-ligne** ; `GET /api/v1/moi/domiciles/<id>/qr.pdf` (PDF individuel authentifié).
- **Back-office** : fiche client → bouton **QR PDF** par domicile (`clients:qr-domicile-pdf`) ; liste
  zones → bouton **planche QR** par zone (`clients:qr-zone-pdf`).
- **App Client** : `QrModal` affiche le QR **généré localement** (lib `qrcode`) depuis le jeton en
  cache → **marche sans réseau** (cache des domiciles `data/domiciles.ts`) ; bouton **Télécharger en
  PDF** (`client.telechargerBinaire` → Filesystem+Share natif / blob web). Bouton « Mon QR » sur chaque
  carte domicile + bannière hors-ligne.
- **Correctif important** : `apps/comptes/services.py::enregistrer_appareil` avait été écrasé par erreur
  (9.13) — **restauré** (signature `utilisateur` positionnel, `jeton_fcm` optionnel) ; la validation du
  jeton est désormais dans la vue. **conftest** : fixture autouse qui **force les simulateurs** en test
  (indépendant du `.env` FCM/CamPay réel). **238 tests back-end** (+8), ruff + migrations OK, client 9 tests.
- **Finition (2026-11-17)** : **logo EcoCity incrusté** au centre de chaque QR (back-end via Pillow,
  correction d'erreur **H** pour rester scannable ; app Client via canvas + `emblem.png`). Mentions
  **« démo » retirées** des libellés PDF (`_safe` + regex `_DEMO` sur zone/repère/titre). Dép. `segno`.

## Prochaine étape
Reste de l'Étape 9 : adaptateur **OSRM** (distances routières) derrière le port itinéraire,
livraison **OTA** du bundle web, 2ᵉ agrégateur de paiement.
Carte de tournée : **compléter les tuiles embarquées** (réseau déthrottlé), **itinéraire tracé**.
Notifications : donner un **e-mail + appareil push** aux admins démo pour voir push/e-mail réels ;
poursuivre la **refonte visuelle** (Accueil, Paiements, Profil, Ma tournée) et ajouter **Sora** (titres).

---

# Étape 10 — Cloisonnement multi-ville (multi-tenant par ville)
**Date : 2026-11-23 · Statut : ✅ Terminée (code)**

## Objectif
Faire d'EcoCity un réseau **multi-villes** où chaque ville est une **équipe autonome** : sa
collecte est indépendante des autres, et chaque acteur ne voit que **sa** ville. Les villes sont
créées par les **super-users dans l'admin Django**. Règles validées avec le porteur :

- **Administrateur** et **super-user Django** = accès **global** (toutes les villes).
- **Superviseur, agent, collecteur, client** = rattachés à **une seule** ville (clé étrangère) ;
  ils ne voient que les données de leur ville.
- La **ville d'un client = celle de l'agent** qui l'enrôle (aucun choix sur le terrain).

## Architecture
Clé de tenant portée par **3 racines** — tout le reste en dérive par chemin ORM :
`zones.Ville` (nouveau modèle) + FK `Zone.ville`, `Client.ville`, `comptes.Utilisateur.ville`
(null = accès global), plus `flotte.Tricycle.ville`. Aucune FK `ville` ajoutée ailleurs : on filtre
via le chemin existant (ex. Tournée → `zone__ville`, Paiement → `client__ville`, Abonnement →
`domicile__client__ville`, DecisionAbsence → `passage__collecte__domicile__client__ville`).

## Ce qui a été livré
- **Modèle `Ville`** (code unique, nom, actif, historisé) dans `apps/zones` ; FK ajoutées et
  **migration de données** (`zones/0004`) : ville par défaut « DLA — Douala », rétro-remplissage
  de toutes les zones/clients/tricycles + personnel non-administrateur ; puis passage des FK en
  `null=False` (`zones/0005`, `clients/0005`, `flotte/0003`).
- **Couche d'accès** `apps/comptes/acces.py` : `acces_global` (super-user / administrateur /
  requête non authentifiée = ouvert tant que l'auth web n'est pas branchée), `ville_de`,
  `restreindre(qs, user, chemin=…)` (acteur sans ville → ne voit **rien**), et
  `assert_meme_ville(user, objet, chemin=…)` (accès croisé par pk → **404** « invisible », pour ne
  pas révéler l'existence des données d'une autre ville ; `Http404` géré par le back-office ET DRF).
- **Enrôlement** : `enroler_domicile(agent=…)` fixe la ville du client sur celle de l'agent, et
  `zone_pour_point(ville=…)` résout la zone **dans cette ville** ; auto-inscription publique
  rattachée à la zone trouvée (ou ville par défaut si hors zone).
- **Scoping** appliqué à **toutes les vues back-office** (clients, collectes/tournées, paiements,
  abonnements/relances, flotte, réclamations, rapports/tableau de bord & rentabilité, pilote, zones,
  tarification) et aux **endpoints superviseur** de l'API (`decisions-absence` liste + décider),
  avec gardes `assert_meme_ville` sur les objets ciblés par pk (y compris passages/incidents/prise
  de service côté collecteur).
- **Admin Django** : modèle `Ville` enregistré ; `ville` ajoutée aux admins Utilisateur, Zone,
  Client, Tricycle (colonnes + filtres).
- **Apps mobiles** : le JWT porte `ville_id`/`ville_nom` ; les apps Personnel et Client affichent
  le nom de la ville. Le cloisonnement reste **garanti côté serveur** (querysets filtrés).
- **Seeds** : `seed_demo` crée **deux villes** (DLA — Douala, YDE — Yaoundé), répartit zones/
  clients/personnel, et dote chaque ville de son agent + collecteur (identifiants démo DLA
  conservés : collecteur +237600000002 / « ecocity »).
- **Tests** : `apps/comptes/tests/test_multiville.py` (5 tests) — `acces_global` par rôle,
  enrôlement héritant la ville, `restreindre` par ville, liste/fiche back-office cloisonnées
  (accès croisé → 404), API décisions-absence cloisonnée. **243 tests back-end verts**, ruff OK,
  `makemigrations --check` propre, builds `mobile-personnel`/`mobile-client` OK.

## Limites connues (après cette étape)
- Les **jours fériés** (`zones.JourFerie`) restent **globaux** (une décision pour toutes les
  villes) — cloisonnement par ville reporté.
- L'**admin Django n'est pas cloisonné** : réservé aux super-users (accès global assumé).
- Les **tâches Celery** périodiques (relances, agrégats, réconciliation) traitent **toutes** les
  villes (traitement système, pas une consultation d'acteur). Les sélecteurs exposent un paramètre
  `ville=…` pour les écrans ; les tâches passent `None` (global).
- `seed_demo --force` ne purge pas tout le graphe (Paiement/Avoir/Réclamation/faits/flotte) :
  lacune **pré-existante** sur une base déjà peuplée par d'autres seeds (vitrine/pilote).
- `seed_vitrine`/`seed_pilote` restent **mono-ville** (rattachés à la ville par défaut).

---

## 10.7 — Programme auto-généré par zone + QR garanti pour le réabonnement (2026-11-23)

**Vérification demandée.** Le **programme de collecte est déjà généré automatiquement** à partir
de la **zone du domicile** et de ses **jours de passage** : `souscrire()` → `generer_programme()`
parcourt la période de l'abonnement et crée une collecte pour chaque `jour` de `Zone.jours`
(+ décisions de fériés, exclusion des absences, compensations), en rattachant chaque collecte à
la tournée de la zone/date. Couvert par `test_souscrire_genere_le_programme` (8 collectes =
4 lundis + 4 jeudis). Un domicile **hors zone** (zone nulle) n'a pas de programme : par conception.

**QR garanti.** Nouveau helper idempotent `clients.services.assurer_qr(domicile)` (récupère le QR
attribué actif ou en attribue un). Appelé désormais à l'**enrôlement** (`enroler_domicile`), à
l'**auto-inscription publique** (`inscrire_prospect`) et à la **souscription** (`souscrire`) : ainsi
**chaque client dispose toujours de son QR pour (ré)abonner par scan** (et pour la confirmation de
collecte). L'endpoint agent et `qrpdf.qr_du_domicile` passent par ce helper. Tests :
`test_enroler_attribue_un_qr_automatiquement`, `test_assurer_qr_est_idempotent`,
`test_souscrire_garantit_un_qr_pour_le_reabonnement`. **246 tests verts.**

---

## 10.8 — Fiche QR en PDF à l'enrôlement (app Personnel) (2026-11-23)

À l'enrôlement, l'agent peut **télécharger la fiche QR en PDF**, au **rendu identique** à celui
du dashboard (réutilise `clients.qrpdf.pdf_qr_domicile`). Nouvel endpoint **cloisonné par ville**
`GET /api/v1/agent/domiciles/<id>/qr.pdf` (`AgentQrPdfView`, permission `EstAgent` +
`assert_meme_ville`) ; la réponse d'enrôlement renvoie désormais le chemin `qr_pdf`. Client TS :
`telechargerQrPdfDomicile(id)` (via `telechargerBinaire`) ; app **mobile-personnel** : bouton
« Télécharger le QR (PDF) » sur l'écran de succès (helper `native/telechargerPdf.ts`,
web = blob, natif = Filesystem + feuille de partage). Deps ajoutées à mobile-personnel :
`@capacitor/filesystem`, `@capacitor/share`. Tests : `test_agent_telecharge_la_fiche_qr_en_pdf`,
`test_agent_ne_telecharge_pas_le_qr_d_une_autre_ville`. **248 tests back-end, 16 api-client,
25 mobile-personnel — verts.**

---

## 10.9 — Écran de connexion web du back-office (2026-11-23)

Le back-office est désormais **réservé aux gérants connectés**. Écran de connexion
**téléphone + mot de passe** (`/connexion/`, `apps/comptes/views_web.py` + `templates/connexion.html`),
déconnexion `/deconnexion/`. Middleware `apps.core.middleware.ExigerConnexionBackOffice` :
visiteur non connecté → redirigé vers la connexion (`?next=`) ; compte d'un rôle non habilité
(client/agent/collecteur) → 403 ; exemptions : `/connexion`, `/deconnexion`, `/admin`, `/api/`,
`/rejoindre`, assets. Seuls **administrateur / superviseur** (ou super-user) accèdent.

Conséquences : `acteur_courant` renvoie l'utilisateur **réellement connecté** (fin du repli
« administrateur de secours ») ; `acces_global` ne traite plus l'anonyme comme global. Le
**cloisonnement par ville devient visible dans le back-office** : un superviseur connecté ne
voit que sa ville (clients, tournées, paiements…). `base.html` affiche le gérant + sa ville et
câble la déconnexion. 2FA (django-otp) reportée.

Tests : `apps/comptes/tests/test_connexion.py` (affichage, connexion valide/invalide, rôle non
habilité refusé, 403 rôle terrain, redirection sans session, déconnexion, superviseur ne voit
que sa ville). Les tests back-office ouvrent une session gérant (fixture `_session_gerant`).
**256 tests back-end verts**, ruff OK. Connexion démo : `+237600000000` / `ecocity`.

---
