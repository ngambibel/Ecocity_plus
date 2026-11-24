"""Tests du service `creer_collecteur` (création d'un compte collecteur par un gérant/agent)."""

import pytest

from apps.audit.models import Action, JournalAudit
from apps.comptes.models import Role, Utilisateur
from apps.comptes.services import creer_collecteur
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.zones.models import Ville

pytestmark = pytest.mark.django_db


@pytest.fixture
def ville():
    return Ville.objects.create(code="AAA", nom="VilleA")


def test_creer_collecteur_role_ville_et_mot_de_passe(ville):
    col = creer_collecteur(ville=ville, telephone="+237675000001", nom="Awa", mot_de_passe="x7kLmQ2p")
    assert col.role == Role.COLLECTEUR
    assert col.ville == ville
    assert col.telephone_verifie is True
    assert col.check_password("x7kLmQ2p")  # mot de passe saisi par le créateur, utilisable
    assert JournalAudit.objects.filter(action=Action.CREATION_UTILISATEUR, objet_id=str(col.pk)).exists()


def test_creer_collecteur_telephone_unique(ville):
    creer_collecteur(ville=ville, telephone="+237675000001", nom="Awa", mot_de_passe="x7kLmQ2p")
    with pytest.raises(ErreurConflit):
        creer_collecteur(ville=ville, telephone="+237675000001", nom="Bis", mot_de_passe="x7kLmQ2p")


def test_creer_collecteur_sans_ville_refuse():
    with pytest.raises(ErreurValidation):
        creer_collecteur(ville=None, telephone="+237675000002", nom="X", mot_de_passe="x7kLmQ2p")


def test_creer_collecteur_telephone_invalide_refuse(ville):
    with pytest.raises(ErreurValidation):
        creer_collecteur(ville=ville, telephone="pas-un-numero", nom="X", mot_de_passe="x7kLmQ2p")
    assert not Utilisateur.objects.filter(nom="X").exists()
