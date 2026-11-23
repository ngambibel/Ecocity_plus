"""Enregistrement d'appareil (jeton FCM) : un seul appareil actif par utilisateur."""

import pytest
from rest_framework.test import APIClient

from apps.comptes.models import Appareil, Role, Utilisateur
from apps.comptes.services import enregistrer_appareil

pytestmark = pytest.mark.django_db

URL = "/api/v1/appareils/"


def _user(tel="+237600000009"):
    return Utilisateur.objects.create_user(telephone=tel, role=Role.CLIENT, password="x")


def test_enregistre_un_appareil():
    u = _user()
    a = enregistrer_appareil(utilisateur=u, identifiant_appareil="dev-1", jeton_fcm="tok-1", plateforme="android")
    assert a.actif and a.jeton_fcm == "tok-1"


def test_un_seul_appareil_actif_par_utilisateur():
    u = _user()
    enregistrer_appareil(utilisateur=u, identifiant_appareil="dev-1", jeton_fcm="tok-1", plateforme="android")
    enregistrer_appareil(utilisateur=u, identifiant_appareil="dev-2", jeton_fcm="tok-2", plateforme="android")
    actifs = Appareil.objects.filter(utilisateur=u, actif=True)
    assert actifs.count() == 1
    assert actifs.get().identifiant_appareil == "dev-2"


def test_rotation_du_jeton_sur_le_meme_appareil():
    u = _user()
    enregistrer_appareil(utilisateur=u, identifiant_appareil="dev-1", jeton_fcm="tok-1", plateforme="android")
    enregistrer_appareil(utilisateur=u, identifiant_appareil="dev-1", jeton_fcm="tok-2", plateforme="android")
    assert Appareil.objects.filter(utilisateur=u).count() == 1
    assert Appareil.objects.get(utilisateur=u).jeton_fcm == "tok-2"


def test_endpoint_rejette_jeton_vide():
    u = _user()
    c = APIClient()
    c.force_authenticate(user=u)
    corps = {"identifiant_appareil": "dev-1", "jeton_fcm": "", "plateforme": "android"}
    assert c.post(URL, corps, format="json").status_code == 400


def test_endpoint_exige_authentification():
    corps = {"identifiant_appareil": "d", "jeton_fcm": "t", "plateforme": "android"}
    assert APIClient().post(URL, corps, format="json").status_code == 401


def test_endpoint_enregistre_pour_le_compte_connecte():
    u = _user()
    c = APIClient()
    c.force_authenticate(user=u)
    corps = {"identifiant_appareil": "dev-1", "jeton_fcm": "tok-1", "plateforme": "android"}
    r = c.post(URL, corps, format="json")
    assert r.status_code == 201
    assert Appareil.objects.filter(utilisateur=u, actif=True).count() == 1
