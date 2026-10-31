# EcoCity — App Personnel (Ionic + React + Capacitor)

App terrain du **personnel** (collecteur hors ligne ; superviseur et agent à suivre).
Elle consomme l'API `/api/v1` via le client `@ecocity/api-client` (`packages/api-client`).

Framework figé à l'Étape 0 (décision du 2026-10-26) : **Ionic + React + Capacitor**.

## Pile
- **Vite** (build web) + **React 18** + **@ionic/react** (UI) + **@ionic/react-router** (RR5).
- **Capacitor 6** : `Preferences` (stockage jetons + cache), `Geolocation`, `Camera`,
  `Network`, `BarcodeScanner` (scan QR — Étape 5.10).
- Client API consommé en **source TS** via l'alias Vite `@ecocity/api-client`
  (voir `vite.config.ts`) — pas d'étape de publication dans le monorepo.

## Écrans (état actuel)
- **Connexion** (`/connexion`) : téléphone E.164 + mot de passe → JWT (claims `role`/`nom`),
  jetons persistés en Preferences, rafraîchissement transparent.
- **Ma tournée** (`/tournee`) : tournée(s) du jour sans montants (§2), arrêts ordonnés avec
  statut, **cache hors ligne** (dernière tournée reçue reservie sans réseau), tirer-pour-rafraîchir.

À venir (Étape 5.10) : file de synchro idempotente, scan QR, photo, prise/clôture de service.

## Développement
```bash
npm install
cp .env.example .env          # VITE_API_BASE_URL (défaut http://localhost:8001)
npm run dev                   # http://localhost:5173
npm test                      # vitest (logique pure : jwt, cache tournée)
npm run build                 # tsc --noEmit + vite build
```
Le back-end doit tourner (`docker compose -f infra/docker-compose.yml up`) et être peuplé
(`manage.py seed_demo`). Compte de démo collecteur : **+237600000002 / ecocity**.

## Natif (Capacitor)
```bash
npm run build
npx cap add android            # (ou ios)
npm run cap:sync
npx cap open android
```
