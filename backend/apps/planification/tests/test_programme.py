"""Tests de la génération de programme, des décisions de férié et des absences."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.clients.models import Absence, StatutCycleVie
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import aujourdhui
from apps.planification.models import StatutCollecte, TypeCollecte
from apps.planification.services import (
    annuler_absence,
    appliquer_absence,
    appliquer_decision_jour_ferie,
    souscrire,
)
from apps.tarification.services import proposer_tarif
from apps.zones.models import DecisionFerie, JourFerie
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

PAIEMENT = dt.date(2026, 1, 5)  # début = 06/01, fin = 05/02 ; zone jours lun(0)+jeu(3)


@pytest.fixture
def domicile():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(
        domicile=dom, montant_mensuel=3000, auteur=agent,
        applicable_a_partir_du=dt.date(2026, 1, 1),
    )
    return dom


def _planifiees(abo):
    return abo.collectes.filter(statut=StatutCollecte.PLANIFIEE, type=TypeCollecte.NORMALE)


def test_souscrire_genere_le_programme(domicile):
    abo, collectes = souscrire(domicile=domicile, duree_mois=1, date_paiement=PAIEMENT)
    domicile.refresh_from_db()
    assert domicile.statut == StatutCycleVie.ACTIF
    normales = _planifiees(abo)
    assert normales.count() == 8  # 4 lundis + 4 jeudis sur 30 jours
    for c in normales:
        assert c.date_effective.weekday() in {0, 3}
        assert c.date_initiale == c.date_effective  # aucun férié
        assert c.tournee_id is not None


def test_souscrire_garantit_un_qr_pour_le_reabonnement(domicile):
    """Après souscription, le domicile a toujours un QR attribué (réabonnement par scan)."""
    from apps.clients.models import StatutQr
    from apps.clients.services import desactiver_qr

    # On désactive le QR posé à l'enrôlement : la souscription doit en réattribuer un.
    for qr in domicile.qr_codes.filter(statut=StatutQr.ATTRIBUE):
        desactiver_qr(qr)
    assert not domicile.qr_codes.filter(statut=StatutQr.ATTRIBUE).exists()

    souscrire(domicile=domicile, duree_mois=1, date_paiement=PAIEMENT)
    assert domicile.qr_codes.filter(statut=StatutQr.ATTRIBUE).count() == 1


def test_ferie_reporter_deplace_la_collecte(domicile):
    abo, _ = souscrire(domicile=domicile, duree_mois=1, date_paiement=PAIEMENT)
    ferie = JourFerie.objects.create(
        date=dt.date(2026, 1, 12), nom="Férié test",
        decision=DecisionFerie.REPORTER, date_report=dt.date(2026, 1, 18),
    )
    n = appliquer_decision_jour_ferie(ferie)
    assert n == 1
    reportee = abo.collectes.get(date_initiale=dt.date(2026, 1, 12), type=TypeCollecte.NORMALE)
    assert reportee.date_effective == dt.date(2026, 1, 18)
    assert reportee.statut == StatutCollecte.PLANIFIEE
    assert _planifiees(abo).count() == 8  # rien perdu


def test_ferie_annuler_avec_prolongation_puis_rejeu(domicile):
    abo, _ = souscrire(domicile=domicile, duree_mois=1, date_paiement=PAIEMENT)
    ferie = JourFerie.objects.create(
        date=dt.date(2026, 1, 12), nom="Férié", decision=DecisionFerie.ANNULER, prolonger=True
    )
    appliquer_decision_jour_ferie(ferie)
    assert abo.collectes.filter(statut=StatutCollecte.ANNULEE_FERIE).count() == 1
    assert abo.collectes.filter(type=TypeCollecte.COMPENSATION).count() == 1
    assert _planifiees(abo).count() == 7

    # Rejeu : on repasse à « maintenir » -> tout revient à 8, sans annulée ni compensation.
    ferie.decision = DecisionFerie.MAINTENIR
    ferie.save()
    appliquer_decision_jour_ferie(ferie)
    assert abo.collectes.filter(statut=StatutCollecte.ANNULEE_FERIE).count() == 0
    assert abo.collectes.filter(type=TypeCollecte.COMPENSATION).count() == 0
    assert _planifiees(abo).count() == 8


def test_absence_retire_collectes_et_compense(domicile):
    abo, _ = souscrire(domicile=domicile, duree_mois=1, date_paiement=PAIEMENT)
    absence = Absence.objects.create(
        domicile=domicile, debut=dt.date(2026, 1, 12), fin=dt.date(2026, 1, 15), prolonger=True
    )
    appliquer_absence(absence)
    absence.refresh_from_db()
    assert abo.collectes.filter(statut=StatutCollecte.RETIREE_ABSENCE).count() == 2  # lun 12 + jeu 15
    assert absence.nb_collectes_compensees == 2
    assert abo.collectes.filter(type=TypeCollecte.COMPENSATION).count() == 2
    assert _planifiees(abo).count() == 6


def test_absence_couvrant_aujourdhui_passe_le_domicile_absent(domicile):
    hier = aujourdhui() - dt.timedelta(days=1)
    abo, _ = souscrire(domicile=domicile, duree_mois=1, date_paiement=hier)
    absence = Absence.objects.create(
        domicile=domicile, debut=aujourdhui(), fin=aujourdhui() + dt.timedelta(days=5)
    )
    appliquer_absence(absence)
    domicile.refresh_from_db()
    assert domicile.statut == StatutCycleVie.ABSENT

    annuler_absence(absence)
    domicile.refresh_from_db()
    assert domicile.statut == StatutCycleVie.ACTIF
