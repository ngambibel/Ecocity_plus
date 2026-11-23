"""Services des zones : création sans chevauchement, résolution point → zone.

Multi-ville (Étape 10) : chaque zone appartient à une ville. Le contrôle de chevauchement
et la résolution point → zone sont **restreints à la ville** concernée (les villes sont des
territoires distincts ; une zone d'une autre ville ne bloque ni ne capte un point).
"""

from __future__ import annotations

from django.contrib.gis.geos import MultiPolygon, Point

from apps.core.exceptions import ErreurConflit
from apps.zones.models import Ville, Zone


def ville_par_defaut() -> Ville:
    """Ville active par défaut (réseau mono-ville, auto-inscription hors zone, seeds/tests).

    Renvoie la première ville active (la migration 10.1 crée « DLA — Douala »), ou la crée
    si la base n'en contient aucune.
    """
    ville = Ville.objects.filter(actif=True).order_by("cree_le").first()
    if ville is None:
        ville = Ville.objects.create(code="DLA", nom="Douala")
    return ville


def zones_en_conflit(polygone: MultiPolygon, *, ville: Ville, exclure_id=None):
    """Zones actives de `ville` dont le polygone recoupe `polygone` (hors `exclure_id`)."""
    qs = Zone.objects.filter(actif=True, ville=ville, polygone__intersects=polygone)
    if exclure_id is not None:
        qs = qs.exclude(pk=exclure_id)
    return qs


def creer_zone(
    *, code: str, nom: str, polygone: MultiPolygon, jours: list[int],
    prix_plancher: int, capacite_cible: int = 0, ville: Ville | None = None,
) -> Zone:
    """Crée une zone dans `ville`. Refuse si elle chevauche une zone active de la même ville (§2).

    `ville` par défaut : la ville active par défaut (voir `ville_par_defaut`).
    """
    ville = ville or ville_par_defaut()
    conflit = zones_en_conflit(polygone, ville=ville).first()
    if conflit is not None:
        raise ErreurConflit(f"La zone chevauche la zone active {conflit.code}.")
    zone = Zone(
        ville=ville, code=code, nom=nom, polygone=polygone, jours=jours,
        prix_plancher=prix_plancher, capacite_cible=capacite_cible,
    )
    zone.full_clean()
    zone.save()
    return zone


def zone_pour_point(point: Point, *, ville: Ville | None = None) -> Zone | None:
    """Zone active contenant `point` (point-dans-polygone), ou None si hors zone.

    Si `ville` est fournie, seules ses zones sont candidates (cloisonnement multi-ville).
    `covers` est le lookup point-dans-polygone supporté par les colonnes geography.
    """
    qs = Zone.objects.filter(actif=True, polygone__covers=point)
    if ville is not None:
        qs = qs.filter(ville=ville)
    return qs.first()
