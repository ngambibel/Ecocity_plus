"""Tests du paiement Mobile Money : montant serveur, initiation, crédit idempotent."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.abonnements.models import Abonnement, Avoir
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurConflit
from apps.paiements.models import MoyenPaiement, Operateur, StatutPaiement
from apps.paiements.services import (
    avoirs_disponibles,
    crediter_paiement,
    initier_paiement_mobile,
    montant_du,
)
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _domicile(tarif=3000, remise=0, tel="+237655000111"):
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    if not creer_zone_existe():
        creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=tarif)
    agent = Utilisateur.objects.create_user(telephone=f"+23761{tel[-7:]}", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(
        domicile=dom, montant_mensuel=tarif, auteur=agent, remise_pct=remise,
        applicable_a_partir_du=dt.date(2026, 1, 1),
    )
    return dom


def creer_zone_existe():
    from apps.zones.models import Zone
    return Zone.objects.filter(code="Z1").exists()


def test_montant_du_calcule_cote_serveur():
    dom = _domicile(tarif=3000, remise=10)
    assert montant_du(dom, 3) == round(3000 * 3 * 0.9 * 0.95)  # remise fiche 10 % × remise 3 mois 5 %


def test_montant_du_deduit_les_avoirs():
    dom = _domicile(tarif=3000)
    Avoir.objects.create(client=dom.client, montant=1000, motif="remboursement")
    assert avoirs_disponibles(dom.client) == 1000
    assert montant_du(dom, 1) == 2000  # 3000 - 1000


def test_initier_cree_un_paiement_en_attente_sans_abonnement():
    dom = _domicile()
    paiement, resultat = initier_paiement_mobile(
        domicile=dom, duree_mois=1, payeur="+237690000000", operateur=Operateur.MTN
    )
    assert paiement.statut == StatutPaiement.EN_ATTENTE
    assert paiement.moyen == MoyenPaiement.MOBILE_MONEY
    assert paiement.reference_interne.startswith("PAY-")
    assert paiement.reference == resultat.reference_externe  # réf fournisseur stockée
    assert Abonnement.objects.filter(domicile=dom).count() == 0  # pas encore souscrit


def test_crediter_une_seule_fois_meme_rejoue():
    dom = _domicile()
    paiement, _ = initier_paiement_mobile(
        domicile=dom, duree_mois=1, payeur="+237690000000", operateur=Operateur.MTN
    )
    abo1, cree1 = crediter_paiement(paiement, montant_confirme=paiement.montant)
    abo2, cree2 = crediter_paiement(paiement, montant_confirme=paiement.montant)  # rejeu
    abo3, cree3 = crediter_paiement(paiement, montant_confirme=paiement.montant)  # rejeu

    assert cree1 is True and cree2 is False and cree3 is False
    assert abo1 == abo2 == abo3
    assert Abonnement.objects.filter(domicile=dom).count() == 1  # exactement un
    paiement.refresh_from_db()
    assert paiement.statut == StatutPaiement.CONFIRME


def test_ecart_de_montant_refuse_le_credit():
    dom = _domicile()
    paiement, _ = initier_paiement_mobile(
        domicile=dom, duree_mois=1, payeur="+237690000000", operateur=Operateur.ORANGE
    )
    with pytest.raises(ErreurConflit):
        crediter_paiement(paiement, montant_confirme=paiement.montant - 500)
    paiement.refresh_from_db()
    assert paiement.statut == StatutPaiement.EN_ATTENTE  # pas crédité
    assert Abonnement.objects.filter(domicile=dom).count() == 0


def test_credit_consomme_les_avoirs():
    dom = _domicile(tarif=3000)
    Avoir.objects.create(client=dom.client, montant=1000, motif="remboursement")
    paiement, _ = initier_paiement_mobile(
        domicile=dom, duree_mois=1, payeur="+237690000000", operateur=Operateur.MTN
    )
    assert paiement.montant == 2000
    crediter_paiement(paiement, montant_confirme=2000)
    assert avoirs_disponibles(dom.client) == 0  # avoir consommé
