"""Tests des zones : création sans chevauchement et résolution point → zone."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.core.exceptions import ErreurConflit
from apps.zones.models import Zone
from apps.zones.services import creer_zone, zone_pour_point

pytestmark = pytest.mark.django_db


def carre(x0, y0, cote=0.01):
    """MultiPolygon carré (coin bas-gauche (x0,y0)), coords (lon, lat)."""
    p = Polygon(
        [(x0, y0), (x0 + cote, y0), (x0 + cote, y0 + cote), (x0, y0 + cote), (x0, y0)]
    )
    return MultiPolygon(p)


def test_creer_zone_simple():
    z = creer_zone(
        code="AKWA", nom="Akwa", polygone=carre(9.70, 4.05),
        jours=[0, 3], prix_plancher=3000, capacite_cible=120,
    )
    assert z.pk and z.actif
    assert Zone.objects.count() == 1


def test_chevauchement_refuse():
    creer_zone(code="A", nom="A", polygone=carre(9.70, 4.05), jours=[0], prix_plancher=3000)
    with pytest.raises(ErreurConflit):
        creer_zone(
            code="B", nom="B", polygone=carre(9.705, 4.055),  # recoupe A
            jours=[1], prix_plancher=3000,
        )


def test_zones_disjointes_autorisees():
    creer_zone(code="A", nom="A", polygone=carre(9.70, 4.05), jours=[0], prix_plancher=3000)
    z = creer_zone(code="B", nom="B", polygone=carre(9.80, 4.20), jours=[1], prix_plancher=3000)
    assert z.pk


def test_jour_invalide_refuse():
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        creer_zone(code="A", nom="A", polygone=carre(9.70, 4.05), jours=[7], prix_plancher=3000)


def test_zone_pour_point():
    z = creer_zone(code="A", nom="A", polygone=carre(9.70, 4.05), jours=[0], prix_plancher=3000)
    assert zone_pour_point(Point(9.705, 4.055)) == z  # dedans
    assert zone_pour_point(Point(9.90, 4.90)) is None  # hors zone
