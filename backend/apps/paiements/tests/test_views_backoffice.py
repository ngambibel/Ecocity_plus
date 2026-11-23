"""Tests des écrans back-office paiements : liste filtrée, solde, détail + webhook."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse

from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.paiements.models import EvenementWebhook, Operateur
from apps.paiements.services import crediter_paiement, encaisser_especes, initier_paiement_mobile
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


def _domicile(tel="+237655000111"):
    if not creer_zone_existe():
        poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
        creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone=f"+23761{tel[-7:]}", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    return dom


def creer_zone_existe():
    from apps.zones.models import Zone
    return Zone.objects.filter(code="Z1").exists()


@pytest.fixture
def superviseur():
    return Utilisateur.objects.create_user(telephone="+237600000001", role=Role.SUPERVISEUR)


def test_liste_affiche_soldes_et_filtre_par_moyen(client, superviseur):
    cash_dom = _domicile("+237655000111")
    encaisser_especes(domicile=cash_dom, encaisse_par=superviseur)
    mm_dom = _domicile("+237655000222")
    paiement, _ = initier_paiement_mobile(domicile=mm_dom, operateur=Operateur.MTN, payeur="+237690000000")
    crediter_paiement(paiement, montant_confirme=paiement.montant)

    r = client.get(reverse("paiements_web:liste"))
    assert r.status_code == 200
    assert b"MTN Mobile Money" in r.content  # ligne de solde opérateur

    r_mm = client.get(reverse("paiements_web:liste") + "?moyen=mobile_money")
    noms = [p.moyen for p in r_mm.context["paiements"]]
    assert noms and all(m == "mobile_money" for m in noms)


def test_detail_montre_les_evenements_webhook(client):
    dom = _domicile()
    paiement, _ = initier_paiement_mobile(domicile=dom, operateur=Operateur.ORANGE, payeur="+237690000000")
    EvenementWebhook.objects.create(
        fournisseur="campay", identifiant="CP-xyz",
        payload={"status": "SUCCESSFUL"}, reference=paiement.reference_interne,
        paiement=paiement, traite=True, resultat="credite",
    )
    r = client.get(reverse("paiements_web:detail", args=[paiement.pk]))
    assert r.status_code == 200
    assert b"CP-xyz" in r.content
    assert paiement.reference_interne.encode() in r.content
