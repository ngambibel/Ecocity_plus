#!/usr/bin/env bash
#
# Télécharge les tuiles des zones de service dans `public/tiles/`
# (embarquées dans l'app pour un fond de carte HORS LIGNE).
#
# Source : notre serveur de tuiles AUTO-HÉBERGÉ (tileserver-gl sur le VPS,
# tuiles OpenMapTiles rendues à partir d'un extrait OpenStreetMap du Cameroun,
# servies par Nginx sous `/tiles/`). On n'utilise plus `tile.openstreetmap.org` :
# sa politique d'usage interdit le téléchargement en masse (cahier §8).
#
# Idempotent : relançable, saute les tuiles déjà présentes.
# ~250 tuiles (zoom 12-16) ≈ 5-7 Mo. Notre serveur n'impose pas de throttle,
# mais on garde un petit espacement pour rester courtois.
#
# Usage :  bash scripts/telecharger-tuiles.sh
#          TILES_BASE=https://ecocity.city/tiles bash scripts/telecharger-tuiles.sh
#
# Rappel licence : toute carte affichée doit créditer
# « © OpenMapTiles © OpenStreetMap contributors ».
set -u

ICI="$(cd "$(dirname "$0")" && pwd)"
RACINE="$(cd "$ICI/.." && pwd)"
DEST="$RACINE/public/tiles"
UA="EcoCity/1.0 (offline tiles for waste-collection app)"
TILES_BASE="${TILES_BASE:-https://ecocity.city/tiles}"

n=0
while read -r z x y; do
  n=$((n + 1))
  f="$DEST/$z/$x/$y.png"
  [ -s "$f" ] && continue
  mkdir -p "$DEST/$z/$x"
  if ! curl -s -f -A "$UA" --max-time 20 -o "$f" \
       "$TILES_BASE/$z/$x/$y.png"; then
    rm -f "$f"
    echo "ECHEC $z/$x/$y"
  fi
  [ $((n % 25)) -eq 0 ] && echo "progress $n — $(find "$DEST" -name '*.png' | wc -l) OK"
  sleep 0.2
done < <(python "$ICI/tuiles_zones.py")

echo "Terminé : $(find "$DEST" -name '*.png' | wc -l) tuiles."
du -sh "$DEST"
