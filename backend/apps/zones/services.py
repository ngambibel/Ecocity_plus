"""Services des zones : création sans chevauchement, résolution point → zone."""

from __future__ import annotations

from django.contrib.gis.geos import MultiPolygon, Point

from apps.core.exceptions import ErreurConflit
from apps.zones.models import Zone


def zones_en_conflit(polygone: MultiPolygon, *, exclure_id=None):
    """Zones actives dont le polygone recoupe `polygone` (hors `exclure_id`)."""
    qs = Zone.objects.filter(actif=True, polygone__intersects=polygone)
    if exclure_id is not None:
        qs = qs.exclude(pk=exclure_id)
    return qs


def creer_zone(
    *, code: str, nom: str, polygone: MultiPolygon, jours: list[int],
    prix_plancher: int, capacite_cible: int = 0,
) -> Zone:
    """Crée une zone. Refuse si elle chevauche une zone active existante (§2)."""
    conflit = zones_en_conflit(polygone).first()
    if conflit is not None:
        raise ErreurConflit(f"La zone chevauche la zone active {conflit.code}.")
    zone = Zone(
        code=code, nom=nom, polygone=polygone, jours=jours,
        prix_plancher=prix_plancher, capacite_cible=capacite_cible,
    )
    zone.full_clean()
    zone.save()
    return zone


def zone_pour_point(point: Point) -> Zone | None:
    """Zone active contenant `point` (point-dans-polygone), ou None si hors zone.

    `covers` est le lookup point-dans-polygone supporté par les colonnes geography.
    """
    return Zone.objects.filter(actif=True, polygone__covers=point).first()
