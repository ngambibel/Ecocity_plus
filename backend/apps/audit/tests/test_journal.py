"""Tests du journal d'audit : traçabilité et ajout seul."""

import pytest

from apps.audit.models import Action, JournalAudit
from apps.audit.services import journaliser
from apps.comptes.models import Role, Utilisateur

pytestmark = pytest.mark.django_db


@pytest.fixture
def superviseur():
    return Utilisateur.objects.create_user(telephone="+237655333444", role=Role.SUPERVISEUR)


def test_journaliser_enregistre_acteur_action_objet(superviseur):
    cible = Utilisateur.objects.create_user(telephone="+237655333445", role=Role.COLLECTEUR)
    entree = journaliser(
        acteur=superviseur,
        action=Action.DESACTIVATION_UTILISATEUR,
        objet=cible,
        avant={"is_active": True},
        apres={"is_active": False},
        adresse_ip="10.0.0.9",
    )
    assert entree.acteur == superviseur
    assert entree.objet == cible
    assert entree.avant == {"is_active": True}
    assert entree.adresse_ip == "10.0.0.9"


def test_action_inconnue_refusee(superviseur):
    with pytest.raises(ValueError):
        journaliser(acteur=superviseur, action="bidouille")


def test_acteur_systeme_autorise():
    entree = journaliser(action=Action.DECISION_FERIE, apres={"date": "2026-12-25"})
    assert entree.acteur is None


def test_journal_en_ajout_seul(superviseur):
    entree = journaliser(acteur=superviseur, action=Action.MODIF_TARIF)
    entree.apres = {"triche": True}
    with pytest.raises(ValueError):
        entree.save()
    with pytest.raises(ValueError):
        entree.delete()
    assert JournalAudit.objects.count() == 1
