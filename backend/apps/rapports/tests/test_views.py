"""Smoke-tests des écrans back-office rapports : tableau de bord + rentabilité."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.urls import reverse

from apps.rapports.models import FaitZoneMois
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


def test_tableau_de_bord_200(client):
    r = client.get(reverse("rapports_web:tableau-de-bord"))
    assert r.status_code == 200
    assert b"Tableau de bord" in r.content


def test_rentabilite_200_avec_donnees(client):
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    z = creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    FaitZoneMois.objects.create(zone=z, annee=2026, mois=10, n_effectuees=10, revenu=30000, cout_total=20000, marge=10000)
    r = client.get(reverse("rapports_web:rentabilite"))
    assert r.status_code == 200
    assert b"Rentabilit" in r.content


def test_page_exports_et_telechargement_excel(client):
    assert client.get(reverse("rapports_web:exports")).status_code == 200
    r = client.get(reverse("rapports_web:telecharger") + "?annee=2026&mois=10&format=excel")
    assert r.status_code == 200
    assert r["Content-Disposition"].startswith("attachment")
    assert r.content[:2] == b"PK"  # xlsx
