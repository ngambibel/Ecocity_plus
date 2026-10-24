"""Tests de l'enregistrement d'appareil : au plus un actif par utilisateur."""

import pytest
from django.db.utils import IntegrityError

from apps.comptes.models import Appareil, Plateforme, Role, Utilisateur
from apps.comptes.services import enregistrer_appareil

pytestmark = pytest.mark.django_db


@pytest.fixture
def collecteur():
    return Utilisateur.objects.create_user(telephone="+237655111222", role=Role.COLLECTEUR)


def test_enregistrer_un_appareil(collecteur):
    appareil = enregistrer_appareil(
        collecteur, identifiant_appareil="tel-A", plateforme=Plateforme.ANDROID
    )
    assert appareil.actif is True
    assert appareil.derniere_connexion is not None


def test_nouvel_appareil_desactive_le_precedent(collecteur):
    a = enregistrer_appareil(collecteur, identifiant_appareil="tel-A", plateforme=Plateforme.ANDROID)
    b = enregistrer_appareil(collecteur, identifiant_appareil="tel-B", plateforme=Plateforme.ANDROID)
    a.refresh_from_db()
    assert a.actif is False
    assert b.actif is True
    assert collecteur.appareils.filter(actif=True).count() == 1


def test_contrainte_base_empeche_deux_appareils_actifs(collecteur):
    Appareil.objects.create(
        utilisateur=collecteur, identifiant_appareil="tel-A",
        plateforme=Plateforme.ANDROID, actif=True,
    )
    with pytest.raises(IntegrityError):
        Appareil.objects.create(
            utilisateur=collecteur, identifiant_appareil="tel-B",
            plateforme=Plateforme.ANDROID, actif=True,
        )


def test_plateforme_inconnue_refusee(collecteur):
    with pytest.raises(ValueError):
        enregistrer_appareil(collecteur, identifiant_appareil="x", plateforme="windows-phone")
