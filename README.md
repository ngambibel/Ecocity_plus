# EcoCity — Collecte de déchets à domicile (Douala)

> ⛔ **Lecture obligatoire avant tout travail : [CAHIER_DE_BORD.md](CAHIER_DE_BORD.md)**

Monolithe modulaire **Django 5.2 + DRF + PostGIS + Celery**, back-office **HTMX**, et deux apps **Capacitor** (Personnel, Client). Paiement Mobile Money via **CamPay**.

Voir le **[cahier de rapport de construction](CAHIER_DE_CONSTRUCTION.md)** pour l'avancement étape par étape.

## Structure du dépôt
```
.
├── backend/            # Django (config/, apps/, templates/, tests/)
├── mobile-personnel/   # Capacitor : agent, collecteur, superviseur (Étape 5)
├── mobile-client/      # Capacitor : client (Étape 7)
├── packages/api-client/# client TypeScript généré depuis OpenAPI
├── infra/              # docker-compose, Caddyfile, scripts
├── EcoCity_Design/         # maquettes back-office (source du thème)
└── EcoCity_App_Client/     # maquettes app client
```

## Démarrage (développement)
```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up --build
```
Puis (ports hôte décalés pour cohabiter avec d'autres projets) :
- Back-office : http://localhost:8001/
- Schéma API (Swagger) : http://localhost:8001/api/schema/swagger/
- Console MinIO : http://localhost:9001 (minioadmin / minioadmin)
- Postgres exposé sur `localhost:5433`, Redis sur `localhost:6380` (internes : 5432 / 6379).

### Commandes utiles
```bash
# Dans le conteneur web
docker compose -f infra/docker-compose.yml exec web python manage.py migrate
docker compose -f infra/docker-compose.yml exec web python manage.py createsuperuser
docker compose -f infra/docker-compose.yml exec web pytest
docker compose -f infra/docker-compose.yml exec web ruff check .
```

## Invariants (architecture §2)
- **Argent** : entiers FCFA (`BigIntegerField`), aucun flottant.
- **Temps** : `USE_TZ=True`, `TIME_ZONE="Africa/Douala"`, dates de collecte en `DateField`.
- **Règles métier dans les services**, jamais dans les vues/serializers/signaux.
- **Idempotence** de toute action venant de l'extérieur ; **le serveur est l'autorité**.
