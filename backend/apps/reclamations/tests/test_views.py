"""Tests de l'écran back-office réclamations : file + décision (trancher)."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse

from apps.abonnements.models import Avoir
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import aujourdhui
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.reclamations.models import StatutReclamation
from apps.reclamations.services import creer_reclamation
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


@pytest.fixture
def reclamation():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    Utilisateur.objects.create_user(telephone="+237600000000", role=Role.ADMINISTRATEUR, nom="Admin")
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, cs = souscrire(domicile=dom, duree_mois=1, date_paiement=aujourdhui())
    c = next(x for x in cs if x.statut == StatutCollecte.PLANIFIEE)
    return creer_reclamation(collecte=c, par=None, motif="non collecté")


def test_liste_200(client, reclamation):
    r = client.get(reverse("reclamations_web:liste"))
    assert r.status_code == 200
    assert b"trancher" in r.content.lower() or b"Accepter" in r.content


def test_trancher_accepter_cree_avoir(client, reclamation):
    r = client.post(reverse("reclamations_web:trancher", args=[reclamation.pk]), {"choix": "accepter"})
    assert r.status_code == 302
    reclamation.refresh_from_db()
    assert reclamation.statut == StatutReclamation.ACCEPTEE
    assert Avoir.objects.filter(client=reclamation.client).exists()
