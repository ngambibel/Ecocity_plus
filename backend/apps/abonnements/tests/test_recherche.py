"""Tests de la barre de recherche d'abonnements (back-office gérant), cloisonnée par ville."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.db.backends.postgresql.psycopg_any import DateRange
from django.urls import reverse

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.zones.models import Ville
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _carre(x0, y0, cote=0.02):
    return MultiPolygon(Polygon([(x0, y0), (x0 + cote, y0), (x0 + cote, y0 + cote), (x0, y0 + cote), (x0, y0)]))


def _abonnement(dom):
    return Abonnement.objects.create(
        domicile=dom, client=dom.client,
        periode=DateRange(dt.date(2026, 1, 6), dt.date(2026, 2, 5)),
        montant=3000, tarif_mensuel=3000, duree_mois=1, statut=StatutAbonnement.ACTIF,
    )


@pytest.fixture
def deux_villes_abonnees():
    a = Ville.objects.create(code="AAA", nom="VilleA")
    b = Ville.objects.create(code="BBB", nom="VilleB")
    creer_zone(code="ZA", nom="ZA", polygone=_carre(9.70, 4.05), jours=[0, 3], prix_plancher=3000, ville=a)
    creer_zone(code="ZB", nom="ZB", polygone=_carre(10.50, 3.80), jours=[1, 4], prix_plancher=3000, ville=b)
    agent_a = Utilisateur.objects.create_user(telephone="+237650000001", role=Role.AGENT, ville=a)
    agent_b = Utilisateur.objects.create_user(telephone="+237650000002", role=Role.AGENT, ville=b)
    dom_a = enroler_domicile(nom="Awa Dupont", telephone="+237655111222",
                             position=Point(9.705, 4.055), precision_gps=5.0, agent=agent_a)
    dom_b = enroler_domicile(nom="Bello Martin", telephone="+237655333444",
                             position=Point(10.505, 3.805), precision_gps=5.0, agent=agent_b)
    _abonnement(dom_a)
    _abonnement(dom_b)
    sup_a = Utilisateur.objects.create_user(telephone="+237650000011", role=Role.SUPERVISEUR, ville=a)
    return {"a": a, "b": b, "sup_a": sup_a}


def test_recherche_par_nom_cloisonnee(client, deux_villes_abonnees):
    client.force_login(deux_villes_abonnees["sup_a"])
    r = client.get(reverse("abonnements_web:recherche"), {"q": "Dupont"})
    assert r.status_code == 200
    assert b"Awa Dupont" in r.content


def test_recherche_ne_voit_pas_autre_ville(client, deux_villes_abonnees):
    client.force_login(deux_villes_abonnees["sup_a"])
    # Bello est dans la ville B : invisible pour le superviseur de A, même en le cherchant.
    r = client.get(reverse("abonnements_web:recherche"), {"q": "Bello"})
    assert r.status_code == 200
    assert b"Bello Martin" not in r.content


def test_recherche_par_telephone(client, deux_villes_abonnees):
    client.force_login(deux_villes_abonnees["sup_a"])
    r = client.get(reverse("abonnements_web:recherche"), {"q": "655111"})
    assert b"Awa Dupont" in r.content
    r2 = client.get(reverse("abonnements_web:recherche"), {"q": "655333"})
    assert b"Bello Martin" not in r2.content  # téléphone d'une autre ville


def test_recherche_vide_affiche_invite(client, deux_villes_abonnees):
    client.force_login(deux_villes_abonnees["sup_a"])
    r = client.get(reverse("abonnements_web:recherche"))
    assert r.status_code == 200
    assert b"Awa Dupont" not in r.content  # rien tant qu'aucun terme n'est saisi


def test_admin_global_voit_les_deux_villes(client, deux_villes_abonnees):
    admin = Utilisateur.objects.create_user(telephone="+237650000099", role=Role.ADMINISTRATEUR)
    client.force_login(admin)
    r = client.get(reverse("abonnements_web:recherche"), {"q": "o"})
    assert b"Awa Dupont" in r.content and b"Bello Martin" in r.content
