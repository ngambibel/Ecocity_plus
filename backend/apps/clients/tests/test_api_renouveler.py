"""Tests de l'API compte client : domiciles, programme, renouvellement, statut paiement."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.comptes.models import Role, Utilisateur
from apps.paiements.models import Operateur, Paiement, StatutPaiement
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture
def zone():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    return creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)


def _domicile_abonne(tel):
    from apps.clients.services import enroler_domicile
    agent = Utilisateur.objects.create_user(telephone=f"+23761{tel[-7:]}", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    souscrire(domicile=dom, duree_mois=1)
    return dom


def _api(tel):
    user = Utilisateur.objects.create_user(telephone=tel, role=Role.CLIENT, password="x")
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def test_mes_domiciles_et_programme(zone):
    dom = _domicile_abonne("+237655000111")
    api = _api("+237655000111")

    r = api.get("/api/v1/moi/domiciles/")
    assert r.status_code == 200 and len(r.data) == 1
    assert r.data[0]["domicile_id"] == str(dom.pk)
    assert r.data[0]["abonnement_fin"] is not None

    r2 = api.get(f"/api/v1/moi/domiciles/{dom.pk}/programme/")
    assert r2.status_code == 200 and len(r2.data["collectes"]) > 0


def test_renouveler_initie_un_paiement_en_attente(zone):
    dom = _domicile_abonne("+237655000111")
    api = _api("+237655000111")

    r = api.post(
        "/api/v1/moi/renouveler/",
        {"domicile_id": str(dom.pk), "duree_mois": 3, "operateur": Operateur.MTN},
        format="json",
    )
    assert r.status_code == 201
    assert r.data["reference"].startswith("PAY-")
    assert r.data["statut"] == StatutPaiement.EN_ATTENTE
    assert r.data["montant"] == round(3000 * 3 * 0.95)  # 3 mois avec remise −5 %

    # Statut consultable + présent dans l'historique.
    ref = r.data["reference"]
    rs = api.get(f"/api/v1/moi/paiements/{ref}/")
    assert rs.status_code == 200 and rs.data["statut"] == StatutPaiement.EN_ATTENTE
    rh = api.get("/api/v1/moi/paiements/")
    assert any(p["reference"] == ref for p in rh.data)


def test_renouveler_sans_payeur_debite_le_numero_du_compte(zone):
    dom = _domicile_abonne("+237655000111")
    api = _api("+237655000111")
    r = api.post(
        "/api/v1/moi/renouveler/",
        {"domicile_id": str(dom.pk), "duree_mois": 1, "operateur": Operateur.MTN},
        format="json",
    )
    assert r.status_code == 201
    p = Paiement.objects.get(reference_interne=r.data["reference"])
    assert p.payeur == "+237655000111"  # défaut : numéro du compte


def test_renouveler_avec_numero_payeur_saisi(zone):
    """Le client peut payer avec un autre numéro que celui de son compte : c'est lui qui est débité."""
    dom = _domicile_abonne("+237655000111")
    api = _api("+237655000111")
    r = api.post(
        "/api/v1/moi/renouveler/",
        {"domicile_id": str(dom.pk), "duree_mois": 1, "operateur": Operateur.MTN, "payeur": "+237699111222"},
        format="json",
    )
    assert r.status_code == 201
    p = Paiement.objects.get(reference_interne=r.data["reference"])
    assert p.payeur == "+237699111222"  # le numéro saisi est bien celui débité


def test_renouveler_numero_payeur_invalide_refuse(zone):
    dom = _domicile_abonne("+237655000111")
    api = _api("+237655000111")
    r = api.post(
        "/api/v1/moi/renouveler/",
        {"domicile_id": str(dom.pk), "duree_mois": 1, "operateur": Operateur.MTN, "payeur": "abc"},
        format="json",
    )
    assert r.status_code == 400
    assert Paiement.objects.count() == 0


def test_renouveler_operateur_invalide_refuse(zone):
    dom = _domicile_abonne("+237655000111")
    api = _api("+237655000111")
    r = api.post(
        "/api/v1/moi/renouveler/",
        {"domicile_id": str(dom.pk), "duree_mois": 1, "operateur": "paypal"},
        format="json",
    )
    assert r.status_code == 400
    assert Paiement.objects.count() == 0


def test_impossible_de_renouveler_le_domicile_dun_autre(zone):
    dom_autre = _domicile_abonne("+237655000111")
    api = _api("+237655000222")  # autre compte
    r = api.post(
        "/api/v1/moi/renouveler/",
        {"domicile_id": str(dom_autre.pk), "duree_mois": 1, "operateur": Operateur.MTN},
        format="json",
    )
    assert r.status_code == 404
    assert Paiement.objects.count() == 0
