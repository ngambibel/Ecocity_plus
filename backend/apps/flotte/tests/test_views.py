"""Smoke-test de l'écran flotte (fiches tricycles)."""

import pytest
from django.urls import reverse

from apps.flotte.models import Tricycle

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


def test_flotte_liste_200(client):
    from apps.zones.services import ville_par_defaut

    Tricycle.objects.create(code="TRI-1", km=1000, ville=ville_par_defaut())
    r = client.get(reverse("flotte_web:liste"))
    assert r.status_code == 200
    assert b"TRI-1" in r.content
