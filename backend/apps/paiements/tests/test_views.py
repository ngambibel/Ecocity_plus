"""Tests de l'écran back-office paiements : encaissement → reçu + redirection."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse

from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.paiements.models import Paiement, StatutPaiement
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


@pytest.fixture
def domicile(db):
    poly = MultiPolygon(
        Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)])
    )
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    return dom


def test_liste_paiements_affiche(client, domicile):
    r = client.get(reverse("paiements_web:liste"))
    assert r.status_code == 200
    assert b"Paiements" in r.content


def test_encaisser_cree_paiement_et_redirige_vers_recu(client, domicile):
    from apps.zones.services import ville_par_defaut

    superviseur = Utilisateur.objects.create_user(
        telephone="+237600000001", role=Role.SUPERVISEUR, nom="Sup", ville=ville_par_defaut()
    )
    client.force_login(superviseur)
    r = client.post(
        reverse("paiements_web:encaisser"),
        data={"domicile": str(domicile.pk), "duree_mois": "1"},
    )
    assert r.status_code == 302
    paiement = Paiement.objects.get()
    assert paiement.statut == StatutPaiement.CONFIRME
    assert paiement.encaisse_par == superviseur
    assert r.url == reverse("paiements_web:recu", args=[paiement.pk])

    # Le reçu s'affiche avec son numéro.
    page = client.get(r.url)
    assert page.status_code == 200
    assert paiement.recu.encode() in page.content
