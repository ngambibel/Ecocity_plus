"""Tests de l'authentification JWT enrichie (claims rôle / peut_voir_montants)."""

import pytest
from rest_framework_simplejwt.tokens import AccessToken

from apps.comptes.api import JetonAvecRoleSerializer
from apps.comptes.models import Role, Utilisateur

pytestmark = pytest.mark.django_db


def test_le_jeton_porte_le_role_et_les_droits_montant():
    collecteur = Utilisateur.objects.create_user(
        telephone="+237600000002", password="ecocity", role=Role.COLLECTEUR, nom="Paul"
    )
    jeton = JetonAvecRoleSerializer.get_token(collecteur)
    acces = AccessToken(str(jeton.access_token))

    assert acces["role"] == Role.COLLECTEUR
    assert acces["nom"] == "Paul"
    assert acces["peut_voir_montants"] is False


def test_endpoint_token_renvoie_un_jeton_enrichi(client):
    Utilisateur.objects.create_user(
        telephone="+237600000003", password="ecocity", role=Role.SUPERVISEUR, nom="Sup"
    )
    reponse = client.post(
        "/api/v1/auth/token/",
        data={"telephone": "+237600000003", "password": "ecocity"},
        content_type="application/json",
    )
    assert reponse.status_code == 200
    acces = AccessToken(reponse.json()["access"])
    assert acces["role"] == Role.SUPERVISEUR
    assert acces["peut_voir_montants"] is True
