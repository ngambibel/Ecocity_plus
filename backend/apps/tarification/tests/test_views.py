"""Tests des actions back-office de tarification (valider / refuser)."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse

from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.tarification.models import StatutFiche
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


@pytest.fixture
def fiche_en_attente():
    Utilisateur.objects.create_user(telephone="+237600000000", role=Role.ADMINISTRATEUR, nom="Admin")
    agent = Utilisateur.objects.create_user(telephone="+237600000001", role=Role.AGENT)
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0], prix_plancher=3000)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    return proposer_tarif(domicile=dom, montant_mensuel=2000, auteur=agent)  # sous plancher -> en attente


def test_valider_via_vue(client, fiche_en_attente):
    resp = client.post(reverse("tarification:valider", args=[fiche_en_attente.pk]))
    assert resp.status_code == 302
    fiche_en_attente.refresh_from_db()
    assert fiche_en_attente.statut == StatutFiche.VALIDEE


def test_refuser_via_vue_avec_motif_prompt(client, fiche_en_attente):
    resp = client.post(
        reverse("tarification:refuser", args=[fiche_en_attente.pk]),
        HTTP_HX_REQUEST="true", HTTP_HX_PROMPT="tarif hors politique",
    )
    assert resp.status_code == 200  # fragment HTMX
    fiche_en_attente.refresh_from_db()
    assert fiche_en_attente.statut == StatutFiche.REFUSEE
    assert fiche_en_attente.motif == "tarif hors politique"
