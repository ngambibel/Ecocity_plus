"""Tests des écrans live back-office : tournées, tournée live, décisions."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse

from apps.clients.services import attribuer_qr, enroler_domicile
from apps.collectes.models import DecisionAbsence, StatutPassage
from apps.collectes.services import declarer_incident
from apps.comptes.models import Role, Utilisateur
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))

POS = Point(9.705, 4.055)


@pytest.fixture
def decision():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    Utilisateur.objects.create_user(telephone="+237600000000", role=Role.ADMINISTRATEUR, nom="Admin")
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    collecteur = Utilisateur.objects.create_user(telephone="+237600000010", role=Role.COLLECTEUR)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=POS, precision_gps=5.0)
    attribuer_qr(dom)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    c = next(x for x in collectes if x.statut == StatutCollecte.PLANIFIEE)
    _p, dec = declarer_incident(
        c, collecteur=collecteur, identifiant="w-inc",
        horodatage_appareil=dt.datetime(c.date_effective.year, c.date_effective.month, c.date_effective.day, 8, 0,
                                        tzinfo=dt.timezone(dt.timedelta(hours=1))),
        position=POS, statut=StatutPassage.CLIENT_ABSENT, photo="p.jpg",
    )
    return {"collecte": c, "decision": dec}


def test_tournees_et_live(client, decision):
    c = decision["collecte"]
    assert client.get(reverse("collectes_web:tournees")).status_code == 200
    assert client.get(reverse("collectes_web:tournee-live", args=[c.tournee.pk])).status_code == 200


def test_decisions_liste(client, decision):
    resp = client.get(reverse("collectes_web:decisions"))
    assert resp.status_code == 200
    assert b"Awa" in resp.content


def test_affecter_collecteur_web(client, decision):
    c = decision["collecte"]
    collecteur = Utilisateur.objects.get(telephone="+237600000010")
    resp = client.post(
        reverse("collectes_web:tournee-affecter", args=[c.tournee.pk]),
        {"collecteur": str(collecteur.pk)},
        HTTP_HX_REQUEST="true",
    )
    assert resp.status_code == 200
    c.tournee.refresh_from_db()
    assert c.tournee.collecteur_id == collecteur.pk
    # Retrait : collecteur vide.
    client.post(reverse("collectes_web:tournee-affecter", args=[c.tournee.pk]), {"collecteur": ""})
    c.tournee.refresh_from_db()
    assert c.tournee.collecteur_id is None


def test_trancher_rattrapage(client, decision):
    dec = decision["decision"]
    resp = client.post(reverse("collectes_web:decision-trancher", args=[dec.pk]), {"choix": "rattrapage"})
    assert resp.status_code in (200, 302)
    dec.refresh_from_db()
    assert dec.decide_le is not None and dec.decision == "rattrapage"
    assert DecisionAbsence.objects.filter(decide_le__isnull=True).count() == 0
