"""Utilitaires géographiques (architecture §2 : positions en geography SRID 4326).

`distance_m` mesure une distance en **mètres** entre deux points (lon, lat) par la
formule de haversine — suffisant et sans requête DB pour le géorepérage 50 m (§6).
"""

from __future__ import annotations

import math

#: Rayon moyen de la Terre, en mètres.
RAYON_TERRE_M = 6_371_000.0


def distance_m(lon_a: float, lat_a: float, lon_b: float, lat_b: float) -> float:
    """Distance haversine en mètres entre deux points (longitude, latitude en degrés)."""
    phi1, phi2 = math.radians(lat_a), math.radians(lat_b)
    dphi = math.radians(lat_b - lat_a)
    dlambda = math.radians(lon_b - lon_a)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * RAYON_TERRE_M * math.asin(math.sqrt(a))


def distance_points_m(point_a, point_b) -> float:
    """Distance en mètres entre deux objets GEOS `Point` (x=lon, y=lat)."""
    return distance_m(point_a.x, point_a.y, point_b.x, point_b.y)
