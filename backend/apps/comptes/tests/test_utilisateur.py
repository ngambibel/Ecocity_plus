"""Tests du modèle Utilisateur : téléphone unique, rôles, règles d'accès."""

import pytest
from django.core.exceptions import ValidationError

from apps.comptes.models import Role, Utilisateur

pytestmark = pytest.mark.django_db


def test_create_user_par_telephone():
    u = Utilisateur.objects.create_user(
        telephone="+237655000001", password="motdepasse", role=Role.CLIENT, nom="Awa"
    )
    assert u.check_password("motdepasse")
    assert u.is_active is True
    assert u.is_staff is False
    assert str(u) == "Awa (Client)"


def test_create_superuser_est_administrateur():
    admin = Utilisateur.objects.create_superuser(
        telephone="+237655000002", password="x"
    )
    assert admin.is_staff and admin.is_superuser
    assert admin.role == Role.ADMINISTRATEUR


def test_telephone_unique():
    # Le manager fait full_clean() : le doublon est refusé en amont de la base.
    Utilisateur.objects.create_user(telephone="+237655000003", role=Role.AGENT)
    with pytest.raises(ValidationError):
        Utilisateur.objects.create_user(telephone="+237655000003", role=Role.COLLECTEUR)


@pytest.mark.parametrize("mauvais", ["06abc", "téléphone", "+", "12"])
def test_telephone_doit_etre_e164(mauvais):
    with pytest.raises(ValidationError):
        Utilisateur.objects.create_user(telephone=mauvais, role=Role.CLIENT)


def test_collecteur_ne_voit_pas_les_montants():
    collecteur = Utilisateur.objects.create_user(
        telephone="+237655000004", role=Role.COLLECTEUR
    )
    admin = Utilisateur.objects.create_user(
        telephone="+237655000005", role=Role.ADMINISTRATEUR
    )
    assert collecteur.peut_voir_montants is False
    assert admin.peut_voir_montants is True
    assert admin.est_personnel_web is True
    assert collecteur.est_personnel_web is False
