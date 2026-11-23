"""Tests de l'enrôlement, des QR et du déménagement."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.clients.models import Client, Domicile, StatutCycleVie, StatutQr
from apps.clients.services import (
    attribuer_qr,
    demenager,
    desactiver_qr,
    enroler_domicile,
    generer_qr,
)
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture
def zone_akwa():
    poly = MultiPolygon(
        Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)])
    )
    return creer_zone(code="AKWA", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)


def test_enroler_resout_la_zone_et_cree_prospect(zone_akwa):
    dom = enroler_domicile(
        nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055),
        precision_gps=8.0, repere="portail bleu", nb_personnes=4,
    )
    assert dom.zone == zone_akwa
    assert dom.statut == StatutCycleVie.PROSPECT
    assert dom.client.statut_global == StatutCycleVie.PROSPECT
    assert Client.objects.count() == 1


def test_precision_insuffisante_refusee(zone_akwa):
    with pytest.raises(ErreurValidation):
        enroler_domicile(
            nom="Ndi", telephone="+237655000112", position=Point(9.705, 4.055),
            precision_gps=25.0,
        )


def test_hors_zone_autorise_mais_signale():
    dom = enroler_domicile(
        nom="Loin", telephone="+237655000113", position=Point(10.5, 5.5), precision_gps=5.0
    )
    assert dom.zone is None
    assert dom.hors_zone is True


def test_plusieurs_domiciles_par_client(zone_akwa):
    dom1 = enroler_domicile(
        nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0
    )
    dom2 = enroler_domicile(
        position=Point(9.706, 4.056), precision_gps=5.0, nom="x", telephone="+237655000111",
        client=dom1.client,
    )
    assert dom1.client == dom2.client
    assert dom1.client.domiciles.count() == 2


def test_qr_attribution_et_desactivation(zone_akwa):
    dom = enroler_domicile(
        nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0
    )
    qr = attribuer_qr(dom)
    assert qr.statut == StatutQr.ATTRIBUE and qr.domicile == dom and qr.attribue_le
    assert len(qr.jeton) == 32  # 128 bits en hexadécimal
    desactiver_qr(qr)
    qr.refresh_from_db()
    assert qr.statut == StatutQr.DESACTIVE


def test_enroler_attribue_un_qr_automatiquement(zone_akwa):
    """Chaque domicile reçoit son QR dès l'enrôlement (pour la collecte et le réabonnement)."""
    dom = enroler_domicile(
        nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0
    )
    qrs = dom.qr_codes.filter(statut=StatutQr.ATTRIBUE)
    assert qrs.count() == 1
    assert len(qrs.first().jeton) == 32  # 128 bits


def test_assurer_qr_est_idempotent(zone_akwa):
    from apps.clients.services import assurer_qr

    dom = enroler_domicile(
        nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0
    )
    qr1 = assurer_qr(dom)  # déjà posé à l'enrôlement
    qr2 = assurer_qr(dom)
    assert qr1.pk == qr2.pk
    assert dom.qr_codes.filter(statut=StatutQr.ATTRIBUE).count() == 1


def test_qr_deja_attribue_refuse(zone_akwa):
    dom = enroler_domicile(
        nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0
    )
    qr = generer_qr()
    attribuer_qr(dom, qr=qr)
    with pytest.raises(ErreurConflit):
        attribuer_qr(dom, qr=qr)


def test_demenagement_clot_ancien_et_cree_nouveau(zone_akwa):
    dom = enroler_domicile(
        nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0
    )
    nouveau = demenager(dom, nouvelle_position=Point(9.708, 4.058), precision_gps=6.0)
    dom.refresh_from_db()
    assert dom.actif is False and dom.actif_jusquau is not None
    assert nouveau.actif is True and nouveau.client == dom.client
    assert Domicile.objects.filter(client=dom.client).count() == 2
