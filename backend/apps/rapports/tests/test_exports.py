"""Tests des exports Excel/PDF et de la décision « marge négative deux mois »."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Polygon

from apps.rapports.exports import export_zones_mois_excel, export_zones_mois_pdf
from apps.rapports.models import FaitZoneMois
from apps.rapports.services import zones_marge_negative_deux_mois
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _zone(code, decalage=0.0):
    x, y = 9.70 + decalage, 4.05
    poly = MultiPolygon(Polygon([(x, y), (x + 0.01, y), (x + 0.01, y + 0.01), (x, y + 0.01), (x, y)]))
    return creer_zone(code=code, nom=code, polygone=poly, jours=[0, 3], prix_plancher=3000)


def test_export_excel_renvoie_un_xlsx():
    z = _zone("Z1")
    FaitZoneMois.objects.create(zone=z, annee=2026, mois=5, n_effectuees=10, revenu=30000, cout_total=20000, marge=10000)
    octets = export_zones_mois_excel(2026, 5)
    assert octets[:2] == b"PK"  # signature d'archive ZIP (xlsx)


def test_export_pdf_renvoie_un_pdf():
    z = _zone("Z1")
    FaitZoneMois.objects.create(zone=z, annee=2026, mois=5, n_effectuees=10, revenu=30000, cout_total=20000, marge=10000)
    octets = export_zones_mois_pdf(2026, 5)
    assert octets[:4] == b"%PDF"


def test_zones_marge_negative_deux_mois():
    a = _zone("ZA", 0.0)
    b = _zone("ZB", 0.05)
    # ZA : négative en avril ET mai -> à décider.
    FaitZoneMois.objects.create(zone=a, annee=2026, mois=4, revenu=1000, cout_total=3000, marge=-2000)
    FaitZoneMois.objects.create(zone=a, annee=2026, mois=5, revenu=1000, cout_total=3000, marge=-2000)
    # ZB : négative en mai seulement -> pas encore.
    FaitZoneMois.objects.create(zone=b, annee=2026, mois=4, revenu=5000, cout_total=3000, marge=2000)
    FaitZoneMois.objects.create(zone=b, annee=2026, mois=5, revenu=1000, cout_total=3000, marge=-2000)

    zones = zones_marge_negative_deux_mois(2026, 5)
    codes = [z.code for z in zones]
    assert codes == ["ZA"]
