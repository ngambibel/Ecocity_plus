"""Smoke-test de l'écran flotte (fiches tricycles)."""

import pytest
from django.urls import reverse

from apps.flotte.models import Tricycle

pytestmark = pytest.mark.django_db


def test_flotte_liste_200(client):
    Tricycle.objects.create(code="TRI-1", km=1000)
    r = client.get(reverse("flotte_web:liste"))
    assert r.status_code == 200
    assert b"TRI-1" in r.content
