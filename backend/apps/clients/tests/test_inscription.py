"""Tests : enrôlement agent (API) et auto-inscription prospect (page publique)."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.clients.models import Domicile, StatutCycleVie, StatutQr
from apps.clients.services import inscrire_prospect
from apps.comptes.models import Role, Utilisateur
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

URL_AGENT = "/api/v1/agent/enroler/"


@pytest.fixture
def zone():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    return creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)


def _api(role):
    user = Utilisateur.objects.create_user(telephone="+237699000001", role=role, password="x")
    c = APIClient()
    c.force_authenticate(user=user)
    return c


# --- Enrôlement agent ---------------------------------------------------------

def test_agent_enrole_un_domicile_avec_qr(zone):
    api = _api(Role.AGENT)
    r = api.post(URL_AGENT, {
        "nom": "Awa Mballa", "telephone": "+237655000111",
        "lat": 4.055, "lng": 9.705, "precision": 5, "repere": "Villa 7",
        "nb_personnes": 4, "volume": "moyen", "montant_mensuel": 4000,
    }, format="json")
    assert r.status_code == 201
    assert r.data["zone"] == "Z1" and r.data["hors_zone"] is False
    assert r.data["qr_jeton"]
    dom = Domicile.objects.get()
    assert dom.statut == StatutCycleVie.PROSPECT
    assert dom.qr_codes.filter(statut=StatutQr.ATTRIBUE).exists()


def test_agent_precision_insuffisante_refuse(zone):
    api = _api(Role.AGENT)
    r = api.post(URL_AGENT, {
        "nom": "X", "telephone": "+237655000111", "lat": 4.055, "lng": 9.705, "precision": 40,
    }, format="json")
    assert r.status_code == 400
    assert Domicile.objects.count() == 0


def test_enroler_reserve_a_l_agent(zone):
    api = _api(Role.COLLECTEUR)  # mauvais rôle
    r = api.post(URL_AGENT, {"nom": "X", "telephone": "+237655000111", "lat": 4.055, "lng": 9.705, "precision": 5}, format="json")
    assert r.status_code == 403


# --- Inscription prospect (public) -------------------------------------------

def test_inscrire_prospect_cree_client_et_domicile(zone):
    dom = inscrire_prospect(
        nom="Jean Njoya", telephone="+237690000000", position=Point(9.705, 4.055), repere="Rue 4"
    )
    assert dom.statut == StatutCycleVie.PROSPECT
    assert dom.zone == zone
    assert dom.precision_gps is None  # approximatif, à confirmer
    assert dom.client.nom == "Jean Njoya"


def test_page_publique_rejoindre_cree_un_prospect(client, zone):
    assert client.get("/rejoindre/").status_code == 200
    r = client.post("/rejoindre/", {
        "nom": "Rosine Kamga", "telephone": "+237691112233", "email": "r@k.cm",
        "repere": "Carrefour", "volume": "gros", "nb_personnes": 6, "lat": "4.055", "lng": "9.705",
    })
    assert r.status_code == 200
    assert b"Merci" in r.content
    dom = Domicile.objects.get(client__telephone="+237691112233")
    assert dom.statut == StatutCycleVie.PROSPECT


def test_page_publique_telephone_invalide_affiche_erreur(client, zone):
    r = client.post("/rejoindre/", {"nom": "X", "telephone": "pas-un-numero", "lat": "4.05", "lng": "9.70"})
    assert r.status_code == 200
    assert Domicile.objects.count() == 0
