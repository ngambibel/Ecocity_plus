"""Tests de l'API terrain : rôles, tournée sans montants, validation géorepérée, décisions."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse
from rest_framework.test import APIClient

from apps.clients.services import attribuer_qr, enroler_domicile
from apps.collectes.models import StatutPassage
from apps.collectes.services import declarer_incident
from apps.comptes.models import Role, Utilisateur
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

POS = Point(9.705, 4.055)


def _horo(jour):
    return f"{jour.isoformat()}T08:00:00+01:00"


@pytest.fixture
def ctx():
    from apps.zones.services import ville_par_defaut

    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    v = ville_par_defaut()
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT, ville=v)
    collecteur = Utilisateur.objects.create_user(telephone="+237600000010", role=Role.COLLECTEUR, ville=v)
    superviseur = Utilisateur.objects.create_user(telephone="+237600000011", role=Role.SUPERVISEUR, ville=v)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=POS, precision_gps=5.0)
    attribuer_qr(dom)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    collecte = next(c for c in collectes if c.statut == StatutCollecte.PLANIFIEE)
    collecte.tournee.collecteur = collecteur
    collecte.tournee.save(update_fields=["collecteur"])
    return {"collecteur": collecteur, "superviseur": superviseur, "agent": agent, "collecte": collecte}


def test_ma_tournee_sans_montants(ctx):
    client = APIClient()
    client.force_authenticate(ctx["collecteur"])
    c = ctx["collecte"]
    resp = client.get(reverse("collectes_api:ma-tournee"), {"date": c.date_effective.isoformat()})
    assert resp.status_code == 200
    corps = str(resp.data).lower()
    assert "awa" in corps  # le client est listé
    assert "montant" not in corps and "tarif" not in corps  # jamais de montant pour le collecteur


def test_ma_tournee_interdite_a_un_agent(ctx):
    client = APIClient()
    client.force_authenticate(ctx["agent"])
    assert client.get(reverse("collectes_api:ma-tournee")).status_code == 403


def test_passage_valide_puis_georeperage(ctx):
    client = APIClient()
    client.force_authenticate(ctx["collecteur"])
    c = ctx["collecte"]
    base = {"collecte": str(c.pk), "horodatage": _horo(c.date_effective), "methode": "qr"}

    ok = client.post(reverse("collectes_api:passages"),
                     {**base, "identifiant": "dev-ok", "lat": 4.055, "lng": 9.7052}, format="json")
    assert ok.status_code == 201 and ok.data["statut"] == StatutPassage.COLLECTE

    loin = client.post(reverse("collectes_api:passages"),
                       {**base, "identifiant": "dev-loin", "lat": 4.056, "lng": 9.705}, format="json")
    assert loin.status_code == 400 and loin.data["code"] == "validation"


def test_decision_absence_par_superviseur(ctx):
    c = ctx["collecte"]
    _p, decision = declarer_incident(
        c, collecteur=ctx["collecteur"], identifiant="dev-inc",
        horodatage_appareil=dt.datetime(c.date_effective.year, c.date_effective.month, c.date_effective.day, 8, 0,
                                        tzinfo=dt.timezone(dt.timedelta(hours=1))),
        position=POS, statut=StatutPassage.CLIENT_ABSENT, photo="cle.jpg",
    )
    client = APIClient()
    client.force_authenticate(ctx["superviseur"])
    liste = client.get(reverse("collectes_api:decisions-absence"))
    assert liste.status_code == 200 and len(liste.data) == 1

    url = reverse("collectes_api:decider-absence", args=[decision.pk])
    resp = client.post(url, {"choix": "effectuee"}, format="json")
    assert resp.status_code == 200
    c.refresh_from_db()
    assert c.statut == StatutCollecte.EFFECTUEE
