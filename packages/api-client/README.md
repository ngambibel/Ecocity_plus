# @ecocity/api-client

Client TypeScript de l'**API terrain EcoCity** (`/api/v1`), consommé par les deux apps
Capacitor (`mobile-personnel/`, puis `mobile-client/` à l'Étape 7).

> Écrit à la main plutôt que généré depuis OpenAPI : la surface est petite (7 points
> d'API) et le client embarque la logique JWT (rafraîchissement transparent), l'en-tête
> `Idempotency-Key` et le typage métier **sans montant** (§2) — plus simple à tester que
> du code généré. Les types suivent les serializers de `apps/collectes/api/`.

## Contenu
- `EcoCityClient` : connexion JWT (`obtenirJetons`), rafraîchissement auto sur 401,
  puis les appels collecteur (`maTournee`, `validerPassage`, `declarerIncident`,
  `prendreService`, `cloturerService`) et superviseur (`decisionsAbsence`,
  `deciderAbsence`).
- `ApiError` (`{code, message}` + statut, `estDefinitive`/`estAuth`) et `ErreurReseau`
  (pas de réponse → hors ligne, rejouable par la file de synchro).
- `nouvelIdentifiant()` : UUID v4 pour l'idempotence des écritures terrain.

## Utilisation
```ts
import { EcoCityClient, nouvelIdentifiant } from "@ecocity/api-client";

const api = new EcoCityClient({
  baseUrl: "https://api.ecocity.cm",
  onJetons: (j) => persister(j), // Capacitor Preferences côté app
});
await api.obtenirJetons("+237600000002", "secret");
const tournees = await api.maTournee();
await api.validerPassage({
  jeton: qrScanne,
  identifiant: nouvelIdentifiant(), // stable : rejouer la file ne duplique pas
  horodatage: new Date().toISOString(),
  lat, lng,
});
```

## Développement
```bash
npm install
npm test        # vitest
npm run typecheck
```
