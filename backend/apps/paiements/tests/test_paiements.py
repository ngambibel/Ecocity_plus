"""Tests du paiement espèces : reçu numéroté, souscription déclenchée, garde-fous, audit."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.audit.models import Action, JournalAudit
from apps.clients.models import StatutCycleVie
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurAutorisation, ErreurValidation
from apps.paiements.models import MoyenPaiement, Paiement, StatutPaiement
from apps.paiements.services import encaisser_especes, prochain_numero_recu
from apps.tarification.services import proposer_tarif
from apps.zones.models import Zone
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _zone():
    """Crée (une seule fois) la zone de test Z1 (Akwa)."""
    zone = Zone.objects.filter(code="Z1").first()
    if zone is not None:
        return zone
    poly = MultiPolygon(
        Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)])
    )
    return creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)


def _domicile_avec_tarif(tarif=3000, tel="+237655000111"):
    _zone()
    agent = Utilisateur.objects.create_user(
        telephone=f"+23761{tel[-7:]}", role=Role.AGENT
    )
    dom = enroler_domicile(
        nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0
    )
    proposer_tarif(
        domicile=dom, montant_mensuel=tarif, auteur=agent,
        applicable_a_partir_du=dt.date(2026, 1, 1),
    )
    return dom


@pytest.fixture
def superviseur():
    return Utilisateur.objects.create_user(telephone="+237600000001", role=Role.SUPERVISEUR)


def test_sequence_recu_est_monotone():
    a = prochain_numero_recu()
    b = prochain_numero_recu()
    assert b == a + 1


def test_encaissement_cree_recu_abonnement_et_active_domicile(superviseur):
    dom = _domicile_avec_tarif(tarif=3000)
    paiement, abonnement, collectes = encaisser_especes(
        domicile=dom, duree_mois=1, encaisse_par=superviseur
    )
    assert paiement.moyen == MoyenPaiement.ESPECES
    assert paiement.statut == StatutPaiement.CONFIRME
    assert paiement.montant == 3000 == abonnement.montant
    assert paiement.recu.startswith("ESP-")  # reçu numéroté
    assert paiement.abonnement == abonnement
    dom.refresh_from_db()
    assert dom.statut == StatutCycleVie.ACTIF
    assert len(collectes) > 0  # programme généré


def test_recu_incremente_entre_deux_paiements(superviseur):
    d1 = _domicile_avec_tarif(tel="+237655000111")
    d2 = _domicile_avec_tarif(tel="+237655000222")
    p1, *_ = encaisser_especes(domicile=d1, encaisse_par=superviseur)
    p2, *_ = encaisser_especes(domicile=d2, encaisse_par=superviseur)
    assert p2.numero_recu == p1.numero_recu + 1


def test_non_superviseur_refuse():
    dom = _domicile_avec_tarif()
    collecteur = Utilisateur.objects.create_user(telephone="+237600000002", role=Role.COLLECTEUR)
    with pytest.raises(ErreurAutorisation):
        encaisser_especes(domicile=dom, encaisse_par=collecteur)
    assert Paiement.objects.count() == 0


def test_montant_different_du_du_refuse(superviseur):
    dom = _domicile_avec_tarif(tarif=3000)
    with pytest.raises(ErreurValidation):
        encaisser_especes(domicile=dom, encaisse_par=superviseur, montant=2500)


def test_paiement_est_journalise(superviseur):
    dom = _domicile_avec_tarif()
    paiement, *_ = encaisser_especes(domicile=dom, encaisse_par=superviseur)
    entree = JournalAudit.objects.filter(action=Action.PAIEMENT_ESPECES).latest("cree_le")
    assert entree.objet_id == str(paiement.pk)
    assert entree.apres["numero_recu"] == paiement.recu
