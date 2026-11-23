"""Tests du suivi relance/reconquête (sélecteur) et des écrans back-office."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse

from apps.abonnements.selectors import suivi_relance
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import aujourdhui
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.models import Zone
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


def _dom(tel):
    if not Zone.objects.filter(code="Z1").exists():
        poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
        creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone=f"+23761{tel[-7:]}", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    return dom


def test_classement_relancer_reconquerir_couvert():
    auj = aujourdhui()
    dom_r = _dom("+237655000111")
    souscrire(domicile=dom_r, duree_mois=1, date_paiement=auj - dt.timedelta(days=29))  # expire ~demain
    dom_q = _dom("+237655000222")
    souscrire(domicile=dom_q, duree_mois=1, date_paiement=auj - dt.timedelta(days=60))  # expiré ~30 j
    dom_c = _dom("+237655000333")
    souscrire(domicile=dom_c, duree_mois=1, date_paiement=auj)  # bien couvert

    suivi = suivi_relance(aujourd=auj)
    tels_relancer = {x["telephone"] for x in suivi["a_relancer"]}
    tels_reconquerir = {x["telephone"] for x in suivi["a_reconquerir"]}

    assert "+237655000111" in tels_relancer
    assert "+237655000222" in tels_reconquerir
    assert "+237655000333" not in tels_relancer | tels_reconquerir  # couvert


def test_ecran_relances_200(client):
    dom = _dom("+237655000111")
    souscrire(domicile=dom, duree_mois=1, date_paiement=aujourdhui() - dt.timedelta(days=29))
    r = client.get(reverse("abonnements_web:relances"))
    assert r.status_code == 200
    assert b"Relances" in r.content


def test_ecran_ecarts_200(client):
    r = client.get(reverse("paiements_web:ecarts"))
    assert r.status_code == 200
    assert b"rapprochement" in r.content
