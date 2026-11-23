"""QR codes : rendu image, PDF individuel et planche de zone + endpoints."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.clients.models import StatutQr
from apps.clients.qrpdf import pdf_qr_domicile, pdf_qr_zone, qr_du_domicile, qr_png
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture
def zone():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    return creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)


@pytest.fixture
def domicile(zone):
    return enroler_domicile(
        nom="Awa Mballa", telephone="+237655000111", position=Point(9.705, 4.055),
        precision_gps=5, repere="Villa 7", nb_personnes=4, volume="moyen",
    )


def test_qr_png_valide():
    png = qr_png("jeton-test")
    assert png[:8] == b"\x89PNG\r\n\x1a\n"  # signature PNG


def test_qr_du_domicile_attribue_si_absent(domicile):
    qr = qr_du_domicile(domicile)
    assert qr.statut == StatutQr.ATTRIBUE
    assert qr.domicile_id == domicile.pk
    # Idempotent : réappel renvoie le même QR.
    assert qr_du_domicile(domicile).pk == qr.pk


def test_pdf_individuel_est_un_pdf(domicile):
    pdf = pdf_qr_domicile(domicile)
    assert pdf[:4] == b"%PDF"


def test_pdf_zone_multi_pages(zone):
    # 10 domiciles -> 2 pages (9 par page).
    for i in range(10):
        enroler_domicile(
            nom=f"Client {i}", telephone=f"+23765500{i:04d}", position=Point(9.705, 4.055),
            precision_gps=5, repere=f"R{i}", nb_personnes=2, volume="petit",
        )
    from apps.clients.models import Domicile
    pdf = pdf_qr_zone(zone, Domicile.objects.filter(zone=zone))
    assert pdf[:4] == b"%PDF"
    assert pdf.count(b"/Type /Page") >= 2  # au moins 2 pages


def test_domiciles_expose_qr_jeton_au_client(domicile):
    qr_du_domicile(domicile)  # attribue un QR
    user = Utilisateur.objects.create_user(
        telephone=domicile.client.telephone, role=Role.CLIENT, password="x"
    )
    c = APIClient()
    c.force_authenticate(user=user)
    r = c.get("/api/v1/moi/domiciles/")
    assert r.status_code == 200
    assert r.data[0]["qr_jeton"]


def test_endpoint_pdf_client(domicile):
    user = Utilisateur.objects.create_user(
        telephone=domicile.client.telephone, role=Role.CLIENT, password="x"
    )
    c = APIClient()
    c.force_authenticate(user=user)
    r = c.get(f"/api/v1/moi/domiciles/{domicile.pk}/qr.pdf")
    assert r.status_code == 200
    assert r["Content-Type"] == "application/pdf"
