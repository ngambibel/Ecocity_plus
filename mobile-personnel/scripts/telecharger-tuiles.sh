#!/usr/bin/env bash
#
# Télécharge les tuiles OpenStreetMap des zones de service dans `public/tiles/`
# (embarquées dans l'app pour un fond de carte HORS LIGNE).
#
# Idempotent : relançable, saute les tuiles déjà présentes.
# Espacé (2 s/tuile) pour respecter la politique OSM et éviter le throttle
# anti-rafale. ~250 tuiles (zoom 12-16) ≈ 5-7 Mo.
#
# Usage :  bash scripts/telecharger-tuiles.sh
#
# ⚠️ Production : le téléchargement en masse de tuiles OSM publiques n'est PAS
# autorisé par leur politique d'usage. Pour un déploiement réel, héberger ses
# propres tuiles (ou utiliser des tuiles vectorielles PMTiles) et régénérer ce
# dossier depuis cette source.
set -u

ICI="$(cd "$(dirname "$0")" && pwd)"
RACINE="$(cd "$ICI/.." && pwd)"
DEST="$RACINE/public/tiles"
UA="EcoCity/1.0 (offline tiles for waste-collection app)"

n=0
while read -r z x y; do
  n=$((n + 1))
  f="$DEST/$z/$x/$y.png"
  [ -s "$f" ] && continue
  mkdir -p "$DEST/$z/$x"
  if ! curl -s -f -A "$UA" --max-time 20 -o "$f" \
       "https://tile.openstreetmap.org/$z/$x/$y.png"; then
    rm -f "$f"
    echo "ECHEC $z/$x/$y"
  fi
  [ $((n % 25)) -eq 0 ] && echo "progress $n — $(find "$DEST" -name '*.png' | wc -l) OK"
  sleep 2
done < <(python "$ICI/tuiles_zones.py")

echo "Terminé : $(find "$DEST" -name '*.png' | wc -l) tuiles."
du -sh "$DEST"
