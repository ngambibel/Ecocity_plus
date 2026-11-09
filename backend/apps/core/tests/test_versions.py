"""Tests du version-gating des apps mobiles (§9)."""

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.core.versions import analyser_version, evaluer_version

CONFIG = {
    "ecocity-client": {
        "version_minimale": "1.2.0",
        "version_recommandee": "1.5.0",
        "stores": {"android": "https://play.google.com/store/apps/details?id=cm.ecocity.client"},
    },
}


def test_analyser_version():
    assert analyser_version("1.2.3") == (1, 2, 3)
    assert analyser_version("1.2") == (1, 2, 0)
    assert analyser_version("2") == (2, 0, 0)
    assert analyser_version("") is None
    assert analyser_version(None) is None
    assert analyser_version("1.2.x") is None
    assert analyser_version("1.2.3.4") is None


def test_evaluer_obligatoire_en_dessous_du_minimum():
    r = evaluer_version(app="ecocity-client", plateforme="android", version_installee="1.1.0", config=CONFIG)
    assert r["obligatoire"] is True and r["a_jour"] is False
    assert r["url_maj"].startswith("https://play.google.com")


def test_evaluer_version_illisible_force_la_maj():
    r = evaluer_version(app="ecocity-client", plateforme="android", version_installee=None, config=CONFIG)
    assert r["obligatoire"] is True


def test_evaluer_recommandee_entre_min_et_reco():
    r = evaluer_version(app="ecocity-client", plateforme="ios", version_installee="1.3.0", config=CONFIG)
    assert r["obligatoire"] is False and r["recommandee"] is True and r["a_jour"] is False
    assert r["url_maj"] == ""  # pas d'URL iOS configurée


def test_evaluer_a_jour_au_dessus_de_la_reco():
    r = evaluer_version(app="ecocity-client", plateforme="android", version_installee="1.5.0", config=CONFIG)
    assert r["a_jour"] is True and r["obligatoire"] is False and r["recommandee"] is False


@pytest.mark.django_db
@override_settings(APPS_MOBILES=CONFIG)
def test_endpoint_version_gate():
    api = APIClient()
    r = api.get("/api/v1/app/version/", {"app": "ecocity-client", "plateforme": "android", "version": "1.0.0"})
    assert r.status_code == 200 and r.json()["obligatoire"] is True


@pytest.mark.django_db
@override_settings(APPS_MOBILES=CONFIG)
def test_endpoint_accepte_les_entetes():
    api = APIClient()
    r = api.get(
        "/api/v1/app/version/",
        HTTP_X_APP_ID="ecocity-client", HTTP_X_APP_PLATEFORME="android", HTTP_X_APP_VERSION="1.5.0",
    )
    assert r.status_code == 200 and r.json()["a_jour"] is True


@pytest.mark.django_db
@override_settings(APPS_MOBILES=CONFIG)
def test_endpoint_app_inconnue_et_plateforme_invalide():
    api = APIClient()
    assert api.get("/api/v1/app/version/", {"app": "autre", "plateforme": "android", "version": "1"}).status_code == 400
    assert api.get("/api/v1/app/version/", {"app": "ecocity-client", "plateforme": "symbian", "version": "1"}).status_code == 400
