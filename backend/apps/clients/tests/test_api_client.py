"""Tests de l'API compte client : résolution de QR (appartenance, anti-énumération, débit)."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.clients.models import StatutQr
from apps.clients.services import attribuer_qr, desactiver_qr, enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

URL = "/api/v1/moi/qr/resoudre/"


@pytest.fixture(autouse=True)
def _zone_et_cache():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    cache.clear()  # réinitialise les compteurs de débit entre tests
    yield


def _domicile_avec_qr(nom, tel):
    agent = Utilisateur.objects.create_user(telephone=f"+23761{tel[-7:]}", role=Role.AGENT)
    dom = enroler_domicile(nom=nom, telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    qr = attribuer_qr(dom)
    return dom, qr


def _compte(tel):
    return Utilisateur.objects.create_user(telephone=tel, role=Role.CLIENT, password="x")


def _client_api(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def test_resolution_qr_de_mon_domicile():
    dom, qr = _domicile_avec_qr("Awa", "+237655000111")
    api = _client_api(_compte("+237655000111"))
    r = api.post(URL, {"jeton": qr.jeton}, format="json")
    assert r.status_code == 200
    assert r.data["domicile_id"] == str(dom.pk)
    # Remises multi-mois appliquées (3 mois : −5 %, 6 mois : −10 %).
    assert r.data["montants"] == {"1": 3000, "3": round(3000 * 3 * 0.95), "6": round(3000 * 6 * 0.90)}


def test_qr_dun_autre_client_meme_refus_que_qr_inconnu():
    _dom, qr_autre = _domicile_avec_qr("Awa", "+237655000111")
    api = _client_api(_compte("+237655000222"))  # compte qui n'est pas le propriétaire

    r_autre = api.post(URL, {"jeton": qr_autre.jeton}, format="json")
    r_inconnu = api.post(URL, {"jeton": "inexistant"}, format="json")

    assert r_autre.status_code == 404 and r_inconnu.status_code == 404
    assert r_autre.data == r_inconnu.data  # réponse identique (anti-énumération)


def test_qr_desactive_refuse():
    dom, qr = _domicile_avec_qr("Awa", "+237655000111")
    desactiver_qr(qr)
    assert qr.statut == StatutQr.DESACTIVE
    api = _client_api(_compte("+237655000111"))
    r = api.post(URL, {"jeton": qr.jeton}, format="json")
    assert r.status_code == 404


def test_limite_de_debit_dix_par_minute():
    _dom, qr = _domicile_avec_qr("Awa", "+237655000111")
    api = _client_api(_compte("+237655000111"))
    codes = [api.post(URL, {"jeton": qr.jeton}, format="json").status_code for _ in range(11)]
    assert codes[:10] == [200] * 10
    assert codes[10] == 429  # 11e scan dans la minute → refusé
