"""Tests de l'écran de création de zone (dessin de polygone → GeoJSON)."""

import json

import pytest
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.urls import reverse

from apps.zones.models import Zone
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


def _geojson(x0, y0, cote=0.01):
    return json.dumps(
        {
            "type": "Polygon",
            "coordinates": [[[x0, y0], [x0 + cote, y0], [x0 + cote, y0 + cote], [x0, y0 + cote], [x0, y0]]],
        }
    )


def test_page_nouvelle_zone_saffiche(client):
    assert client.get(reverse("zones:nouvelle")).status_code == 200


def test_creation_zone_via_formulaire(client):
    resp = client.post(
        reverse("zones:nouvelle"),
        {"code": "Z9", "nom": "Test", "jours": ["1", "4"], "prix_plancher": "3000",
         "capacite_cible": "80", "geojson": _geojson(9.80, 4.20)},
    )
    assert resp.status_code == 302
    z = Zone.objects.get(code="Z9")
    # Les jours ne se saisissent plus sur la zone : ils viennent des passages de tricycles.
    assert z.jours == [] and z.prix_plancher == 3000


def test_chevauchement_refuse_dans_le_formulaire(client):
    creer_zone(code="Z1", nom="A", polygone=MultiPolygon(Polygon(
        [(9.80, 4.20), (9.81, 4.20), (9.81, 4.21), (9.80, 4.21), (9.80, 4.20)])), jours=[0], prix_plancher=3000)
    resp = client.post(
        reverse("zones:nouvelle"),
        {"code": "Z2", "nom": "B", "jours": ["1"], "prix_plancher": "3000",
         "capacite_cible": "", "geojson": _geojson(9.805, 4.205)},  # recoupe Z1
    )
    assert resp.status_code == 200  # ré-affiche le formulaire avec l'erreur
    assert not Zone.objects.filter(code="Z2").exists()


def test_sans_polygone_refuse(client):
    resp = client.post(
        reverse("zones:nouvelle"),
        {"code": "Z3", "nom": "C", "jours": ["1"], "prix_plancher": "3000", "geojson": ""},
    )
    assert resp.status_code == 200
    assert not Zone.objects.filter(code="Z3").exists()
