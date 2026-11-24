# Tuiles de carte auto-hébergées

Référence (sans données) du fond de carte servi par le VPS, pour remplacer le
serveur public `tile.openstreetmap.org` dont la politique d'usage interdit la
production et bloquait l'accès (cahier §8).

## Chaîne

```
extrait Geofabrik Cameroun (.osm.pbf)
   │  planetiler (profil OpenMapTiles)
   ▼
cameroun.mbtiles  (vecteur, tous zooms ; z>14 par surzoom)
   │  tileserver-gl  (conteneur, service « tileserver » du docker-compose)
   ▼  rend en PNG 256×256 : /styles/basic-preview/{z}/{x}/{y}.png
Nginx  location /tiles/{z}/{x}/{y}.png  → proxy + cache (zone « tiles »)
   ▼
https://ecocity.city/tiles/{z}/{x}/{y}.png   (utilisé par les 3 cartes)
```

- Service Docker : voir `tileserver` dans `docker-compose.yml` (bind `127.0.0.1:8080`,
  **aucun port public**, conforme à la règle 9).
- Nginx : `location ~ ^/tiles/...` dans `etc/nginx/sites-available/ecocity`,
  `upstream ecocity_tiles` + `proxy_cache_path` dans `etc/nginx/conf.d/ecocity-limits.conf`.
- Côté apps : constante `TILES_URL` dans `mobile-*/src/config.ts`
  (`${API_BASE_URL}/tiles/{z}/{x}/{y}.png`).

## Emplacement des données sur le VPS (NON versionné — trop volumineux)

```
/opt/ecocity/deploy/tiles/
├── serve/cameroun.mbtiles      # servi par tileserver-gl (~326 Mo)
├── data/cameroon.osm.pbf       # extrait source (~214 Mo)
├── data/sources/               # données auxiliaires planetiler (~1,4 Go)
└── planetiler.jar              # outil de build (~89 Mo)
```

## Régénérer les tuiles (ex. mise à jour des données OSM)

Depuis `/opt/ecocity/deploy/tiles` (l'IPv6 est cassé sur ce VPS → forcer l'IPv4) :

```bash
# 1. Extrait Cameroun à jour
curl -4 -sL -o data/cameroon.osm.pbf \
  https://download.geofabrik.de/africa/cameroon-latest.osm.pbf

# 2. Construire le mbtiles (planetiler, image Java de Docker Hub)
docker run --rm \
  -e JAVA_TOOL_OPTIONS="-Djava.net.preferIPv4Stack=true -Xmx6g" \
  -v /opt/ecocity/deploy/tiles:/work -w /work eclipse-temurin:21-jre \
  java -jar /work/planetiler.jar \
    --osm-path=/work/data/cameroon.osm.pbf \
    --output=/work/data/cameroun.mbtiles --download --force

# 3. Mettre en service et recharger
mv -f data/cameroun.mbtiles serve/cameroun.mbtiles
cd /opt/ecocity/deploy && docker compose restart tileserver
```

> Remarque : planetiler est distribué sur ghcr.io, injoignable en IPv6 depuis ce
> VPS. On exécute donc le **JAR** (`planetiler.jar`) dans une image Java tirée de
> Docker Hub, qui elle passe.

## Licence

Tuiles dérivées d'OpenMapTiles + données OpenStreetMap. Toute carte affichée
**doit** créditer : « © OpenMapTiles © OpenStreetMap contributors ».
