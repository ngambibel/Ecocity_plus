#!/usr/bin/env python3
"""Liste dédupliquée des tuiles (z/x/y) couvrant les zones de service EcoCity.

Sortie : une ligne « z x y » par tuile sur stdout (ou `--count` pour un récap).
Ne télécharge rien — le téléchargement est fait par `telecharger-tuiles.sh`
(curl côté hôte, qui utilise la CA du proxy d'entreprise).

Rafraîchir les emprises quand les zones changent :
    docker compose -f infra/docker-compose.yml exec -T web python manage.py shell -c \
      "from apps.zones.models import Zone; \
       print([(z.code,)+tuple(round(v,5) for v in z.polygone.extent) for z in Zone.objects.all()])"
puis reporter les (xmin, ymin, xmax, ymax) ci-dessous.
"""
import math
import sys

# Emprises (lon/lat) des zones, lues en base le 2026-11-14.
ZONES = [
    (9.70, 4.05, 9.72, 4.07),      # Z1 Akwa
    (9.68, 4.03, 9.695, 4.045),    # Z2 Bonanjo
    (9.73, 4.06, 9.745, 4.075),    # Z3 Deido
    (9.66, 4.07, 9.675, 4.085),    # Z4 Bonaberi
    (9.78, 3.98, 9.792, 3.992),    # ZD1 Bonapriso (demo)
    (9.78, 3.995, 9.792, 4.007),   # ZD2 Makepe (demo)
    (9.78, 4.01, 9.792, 4.022),    # ZD3 Deido (demo)
    (9.75, 4.00, 9.759, 4.009),    # ZP Akwa Pilote
]
BUFFER = 0.003          # ~330 m de marge autour de chaque zone
ZOOM_MIN, ZOOM_MAX = 12, 16


def lon2x(lon, z):
    return int((lon + 180.0) / 360.0 * (2 ** z))


def lat2y(lat, z):
    r = math.radians(lat)
    return int((1.0 - math.asinh(math.tan(r)) / math.pi) / 2.0 * (2 ** z))


def tuiles():
    vues = set()
    for (xmin, ymin, xmax, ymax) in ZONES:
        xmin -= BUFFER; ymin -= BUFFER; xmax += BUFFER; ymax += BUFFER
        for z in range(ZOOM_MIN, ZOOM_MAX + 1):
            x0, x1 = lon2x(xmin, z), lon2x(xmax, z)
            y0, y1 = lat2y(ymax, z), lat2y(ymin, z)  # y croît vers le sud
            for x in range(min(x0, x1), max(x0, x1) + 1):
                for y in range(min(y0, y1), max(y0, y1) + 1):
                    vues.add((z, x, y))
    return vues


if __name__ == "__main__":
    t = tuiles()
    if "--count" in sys.argv:
        par_zoom = {}
        for (z, _, _) in t:
            par_zoom[z] = par_zoom.get(z, 0) + 1
        print("Total tuiles:", len(t))
        for z in sorted(par_zoom):
            print(f"  z{z}: {par_zoom[z]}")
    else:
        for (z, x, y) in sorted(t):
            print(f"{z} {x} {y}")
