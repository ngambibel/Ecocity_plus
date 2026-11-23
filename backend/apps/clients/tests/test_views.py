"""Tests des écrans et actions back-office clients/QR."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse

from apps.clients.models import QrCode, StatutQr
from apps.clients.services import attribuer_qr, enroler_domicile, generer_qr
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


@pytest.fixture
def domicile():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0], prix_plancher=3000)
    return enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)


def test_liste_et_fiche_clients(client, domicile):
    assert client.get(reverse("clients:liste")).status_code == 200
    resp = client.get(reverse("clients:fiche", args=[domicile.client.pk]))
    assert resp.status_code == 200
    assert b"Awa" in resp.content


def test_qr_generer_lot(client):
    resp = client.post(reverse("clients:qr-generer"), {"n": 5})
    assert resp.status_code == 302
    assert QrCode.objects.filter(statut=StatutQr.LIBRE).count() == 5


def test_qr_desactiver(client, domicile):
    qr = attribuer_qr(domicile)
    resp = client.post(reverse("clients:qr-desactiver", args=[qr.pk]))
    assert resp.status_code == 302
    qr.refresh_from_db()
    assert qr.statut == StatutQr.DESACTIVE


def test_qrcodes_liste(client):
    generer_qr()
    assert client.get(reverse("clients:qrcodes")).status_code == 200
