"""Tests de fumée de l'Étape 1 : l'ossature démarre et le back-office répond."""

import pytest
from django.urls import reverse


def test_reglages_cles():
    """FCFA = entiers, fuseau Douala, TZ active (invariants de l'architecture §2)."""
    from django.conf import settings

    assert settings.TIME_ZONE == "Africa/Douala"
    assert settings.USE_TZ is True
    assert "django.contrib.gis" in settings.INSTALLED_APPS


@pytest.mark.django_db
def test_tableau_de_bord_sert_le_theme(client):
    """La page racine s'affiche via Django avec le thème EcoCity (gérant connecté)."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))
    response = client.get(reverse("rapports_web:tableau-de-bord"))
    assert response.status_code == 200
    assert b"EcoCity" in response.content


def test_schema_openapi_genere(client):
    """drf-spectacular génère bien le schéma (API versionnée prête)."""
    response = client.get("/api/schema/")
    assert response.status_code == 200
