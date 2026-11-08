"""Ordre de passage des tournées — version 2 (§4).

La v1 (`ItinerairePlusProcheVoisin`) posait un ordre « plus proche voisin » sur des
distances euclidiennes en degrés : correct pour trier des arrêts voisins, mais sensible
aux croisements et à la déformation lon/lat. La v2 apporte deux améliorations :

1. **Distance haversine** (mètres, à la surface du globe) au lieu d'euclidienne en degrés :
   une différence de longitude ne « pèse » plus pareil à l'équateur et vers les pôles.
2. **Amélioration 2-opt** : on part de l'ordre plus proche voisin puis on défait les
   croisements par inversions de sous-segments tant que la distance totale diminue.
   Sur une poignée d'arrêts (une zone de collecte) 2-opt atteint quasi systématiquement
   l'optimum, en Python pur, sans service externe.

La fonction de distance est **injectable** (`distance=`) : un futur adaptateur OSRM
fournira des distances **routières réelles** (matrice) via la même interface, sans toucher
aux algorithmes ci-dessous.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from apps.integrations.ports import CalculItineraire

Point = tuple[float, float]  # (lon, lat) en degrés décimaux
Distance = Callable[[Point, Point], float]

RAYON_TERRE_M = 6_371_000.0  # rayon moyen de la Terre (m)

#: Garde-fou : nombre maximal de passes 2-opt (convergence rapide sur de petites tournées).
MAX_PASSES_2OPT = 60


def haversine(a: Point, b: Point) -> float:
    """Distance à la surface du globe entre deux points (lon, lat), en mètres."""
    lon1, lat1 = math.radians(a[0]), math.radians(a[1])
    lon2, lat2 = math.radians(b[0]), math.radians(b[1])
    dlon, dlat = lon2 - lon1, lat2 - lat1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * RAYON_TERRE_M * math.asin(min(1.0, math.sqrt(h)))


def longueur_itineraire(
    depart: Point, arrets: Sequence[Point], ordre: Sequence[int], distance: Distance = haversine
) -> float:
    """Longueur du trajet ouvert dépôt → arrêts (dans `ordre`), en mètres.

    Trajet **ouvert** : on ne compte pas le retour au dépôt (le collecteur termine sa
    tournée sur place), cohérent avec la v1.
    """
    if not ordre:
        return 0.0
    total = distance(depart, arrets[ordre[0]])
    for precedent, suivant in zip(ordre, ordre[1:], strict=False):
        total += distance(arrets[precedent], arrets[suivant])
    return total


def plus_proche_voisin(depart: Point, arrets: Sequence[Point], distance: Distance = haversine) -> list[int]:
    """Ordre glouton : à chaque pas, l'arrêt non visité le plus proche du point courant."""
    restants = list(range(len(arrets)))
    ordre: list[int] = []
    courant = depart
    while restants:
        i = min(restants, key=lambda k: distance(courant, arrets[k]))
        ordre.append(i)
        courant = arrets[i]
        restants.remove(i)
    return ordre


def deux_opt(
    depart: Point,
    arrets: Sequence[Point],
    ordre: Sequence[int],
    distance: Distance = haversine,
    *,
    max_passes: int = MAX_PASSES_2OPT,
) -> list[int]:
    """Améliore `ordre` par 2-opt : inverse les sous-segments qui raccourcissent le trajet.

    Déterministe (premier mouvement améliorant retenu, balayage i<j). S'arrête dès qu'une
    passe complète n'apporte aucune amélioration, ou au bout de `max_passes` passes.
    """
    meilleur_ordre = list(ordre)
    meilleure_longueur = longueur_itineraire(depart, arrets, meilleur_ordre, distance)
    n = len(meilleur_ordre)
    passes = 0
    ameliore = True
    while ameliore and passes < max_passes:
        ameliore = False
        passes += 1
        for i in range(n - 1):
            for j in range(i + 1, n):
                candidat = meilleur_ordre[:i] + meilleur_ordre[i : j + 1][::-1] + meilleur_ordre[j + 1 :]
                longueur = longueur_itineraire(depart, arrets, candidat, distance)
                if longueur + 1e-6 < meilleure_longueur:
                    meilleur_ordre, meilleure_longueur, ameliore = candidat, longueur, True
    return meilleur_ordre


def ordonner(depart: Point, arrets: Sequence[Point], distance: Distance = haversine) -> list[int]:
    """Ordre v2 : amorce plus proche voisin puis amélioration 2-opt."""
    if len(arrets) <= 2:
        return plus_proche_voisin(depart, arrets, distance)
    return deux_opt(depart, arrets, plus_proche_voisin(depart, arrets, distance), distance)


class ItineraireDeuxOpt(CalculItineraire):
    """Adaptateur v2 : plus proche voisin + 2-opt, distance haversine par défaut.

    `distance` est injectable pour brancher plus tard des distances routières (OSRM).
    """

    def __init__(self, distance: Distance = haversine) -> None:
        self._distance = distance

    def ordonner(self, *, depart: Point, arrets: list[Point]) -> list[int]:
        return ordonner(depart, arrets, self._distance)
