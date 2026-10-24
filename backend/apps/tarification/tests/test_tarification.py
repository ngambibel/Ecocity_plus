"""Tests de la tarification : plancher, validation administrateur, fiche en vigueur, audit."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.audit.models import Action, JournalAudit
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.tarification.models import StatutFiche
from apps.tarification.services import (
    fiche_en_vigueur,
    proposer_tarif,
    refuser_fiche,
    valider_fiche,
)
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin():
    return Utilisateur.objects.create_user(telephone="+237655900001", role=Role.ADMINISTRATEUR)


@pytest.fixture
def agent():
    return Utilisateur.objects.create_user(telephone="+237655900002", role=Role.AGENT)


@pytest.fixture
def domicile():
    poly = MultiPolygon(
        Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)])
    )
    creer_zone(code="AKWA", nom="Akwa", polygone=poly, jours=[0], prix_plancher=3000)
    return enroler_domicile(
        nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0
    )


def test_tarif_au_dessus_du_plancher_valide_directement(domicile, agent):
    fiche = proposer_tarif(domicile=domicile, montant_mensuel=3500, auteur=agent)
    assert fiche.statut == StatutFiche.VALIDEE
    assert fiche.validee_par == agent
    assert JournalAudit.objects.filter(action=Action.MODIF_TARIF).count() == 1


def test_tarif_sous_le_plancher_part_en_attente(domicile, agent):
    fiche = proposer_tarif(domicile=domicile, montant_mensuel=2000, auteur=agent, motif="voisin")
    assert fiche.statut == StatutFiche.EN_ATTENTE
    assert fiche.validee_par is None


def test_administrateur_valide_une_fiche_en_attente(domicile, agent, admin):
    fiche = proposer_tarif(domicile=domicile, montant_mensuel=2000, auteur=agent)
    valider_fiche(fiche, par=admin)
    fiche.refresh_from_db()
    assert fiche.statut == StatutFiche.VALIDEE and fiche.validee_par == admin
    assert JournalAudit.objects.filter(action=Action.MODIF_TARIF).count() == 2  # proposition + validation


def test_valider_une_fiche_non_en_attente_echoue(domicile, agent):
    fiche = proposer_tarif(domicile=domicile, montant_mensuel=3500, auteur=agent)  # déjà validée
    with pytest.raises(ErreurConflit):
        valider_fiche(fiche, par=agent)


def test_refus_exige_un_motif(domicile, agent, admin):
    fiche = proposer_tarif(domicile=domicile, montant_mensuel=2000, auteur=agent)
    with pytest.raises(ErreurValidation):
        refuser_fiche(fiche, par=admin, motif="")
    refuser_fiche(fiche, par=admin, motif="hors politique")
    fiche.refresh_from_db()
    assert fiche.statut == StatutFiche.REFUSEE


def test_fiche_en_vigueur_prend_la_plus_recente_applicable(domicile, agent):
    proposer_tarif(
        domicile=domicile, montant_mensuel=3500, auteur=agent,
        applicable_a_partir_du=dt.date(2026, 1, 1),
    )
    recente = proposer_tarif(
        domicile=domicile, montant_mensuel=4000, auteur=agent,
        applicable_a_partir_du=dt.date(2026, 6, 1),
    )
    future = proposer_tarif(
        domicile=domicile, montant_mensuel=5000, auteur=agent,
        applicable_a_partir_du=dt.date(2999, 1, 1),  # pas encore applicable
    )
    en_vigueur = fiche_en_vigueur(domicile, le=dt.date(2026, 10, 24))
    assert en_vigueur == recente
    assert en_vigueur != future


def test_historique_simple_history_present(domicile, agent):
    fiche = proposer_tarif(domicile=domicile, montant_mensuel=3500, auteur=agent)
    assert fiche.history.count() >= 1
