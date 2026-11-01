# EcoCity — App Client (Ionic + React + Capacitor)

App du **client abonné** : voir ses domiciles et leur programme, son historique de paiements,
**renouveler** (bouton ou **scan du QR**) via Mobile Money. Consomme l'API `/api/v1/moi/`
(Étape 7.4) via `@ecocity/api-client`.

## Pile
- Vite + React 18 + `@ionic/react` (+ `@ionic/react-router`, RR5) + Capacitor 6.
- Capacitor : `Preferences` (jetons), `Network`, `BarcodeScanner` (scan QR, natif).
- Client API consommé en source TS via l'alias Vite `@ecocity/api-client`.

## Écrans
- **Connexion** (JWT, jetons persistés) ; thème EcoCity sombre.
- **Accueil / mes domiciles** : statut + fin d'abonnement, **Programme** (modal), **Renouveler**
  (modal) ; bouton **Scanner** (QR → résolution → renouvellement).
- **Renouveler** : durée (1/3/6, montants calculés serveur) → opérateur (MTN/Orange) → **attente**
  (sondage du statut) → **confirmation**.
- **Paiements** : historique. **Profil** : identité + déconnexion.

## Développement
```bash
npm install
cp .env.example .env     # VITE_API_BASE_URL (défaut http://localhost:8001)
npm run dev
npm test                 # vitest
npm run build            # tsc --noEmit + vite build
```
Back-end requis + compte **client** (téléphone = numéro Mobile Money du client). En dev, le
simulateur de paiement reste « en attente » : confirmer le paiement côté back-office/webhook
pour voir la confirmation.

## Natif
```bash
npm run build && npx cap add android && npm run cap:sync && npx cap open android
```
