"""Tests de la connexion web du back-office (gérants) et de la protection des pages.

Vérifie : affichage de l'écran, connexion valide/invalide, refus des rôles non habilités,
redirection des visiteurs non connectés, 403 pour un rôle terrain, et le **cloisonnement par
ville** une fois connecté (un superviseur ne voit que sa ville dans le back-office).
"""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse

from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.zones.models import Ville
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

URL_CONNEXION = "/gestion/connexion/"
URL_ACCUEIL = "/gestion/"


def _carre(x0, y0, cote=0.02):
    return MultiPolygon(Polygon([(x0, y0), (x0 + cote, y0), (x0 + cote, y0 + cote), (x0, y0 + cote), (x0, y0)]))


def test_ecran_connexion_affiche(client):
    r = client.get(URL_CONNEXION)
    assert r.status_code == 200
    assert b"Espace g" in r.content  # « Espace gérant »


def test_backoffice_exige_une_connexion(client):
    r = client.get(URL_ACCUEIL)
    assert r.status_code == 302
    assert URL_CONNEXION in r.headers["Location"]


def test_connexion_valide_redirige_vers_accueil(client):
    Utilisateur.objects.create_user(telephone="+237600000001", role=Role.ADMINISTRATEUR, password="ecocity")
    r = client.post(URL_CONNEXION, {"telephone": "+237600000001", "password": "ecocity"})
    assert r.status_code == 302 and r.headers["Location"] == URL_ACCUEIL
    # La session est ouverte : l'accueil répond maintenant 200.
    assert client.get(URL_ACCUEIL).status_code == 200


def test_connexion_mauvais_mot_de_passe_refuse(client):
    Utilisateur.objects.create_user(telephone="+237600000001", role=Role.ADMINISTRATEUR, password="ecocity")
    r = client.post(URL_CONNEXION, {"telephone": "+237600000001", "password": "faux"})
    assert r.status_code == 200
    assert b"incorrect" in r.content
    assert client.get(URL_ACCUEIL).status_code == 302  # toujours pas connecté


def test_role_non_habilite_refuse(client):
    """Un compte client ne peut pas ouvrir de session back-office."""
    Utilisateur.objects.create_user(telephone="+237655000111", role=Role.CLIENT, password="ecocity")
    r = client.post(URL_CONNEXION, {"telephone": "+237655000111", "password": "ecocity"})
    assert r.status_code == 200
    assert b"gestion" in r.content  # message « réservé au personnel de gestion »
    assert client.get(URL_ACCUEIL).status_code == 302


def test_role_terrain_authentifie_recoit_403(client):
    """Un collecteur authentifié (session forcée) n'accède pas au back-office."""
    collecteur = Utilisateur.objects.create_user(telephone="+237600000002", role=Role.COLLECTEUR)
    client.force_login(collecteur)
    assert client.get(URL_ACCUEIL).status_code == 403


def test_deconnexion_ferme_la_session(client):
    gerant = Utilisateur.objects.create_user(telephone="+237600000001", role=Role.ADMINISTRATEUR)
    client.force_login(gerant)
    assert client.get(URL_ACCUEIL).status_code == 200
    client.get(reverse("comptes_web:deconnexion"))
    assert client.get(URL_ACCUEIL).status_code == 302  # redirigé vers la connexion


def test_superviseur_connecte_ne_voit_que_sa_ville(client):
    a = Ville.objects.create(code="AAA", nom="VilleA")
    b = Ville.objects.create(code="BBB", nom="VilleB")
    creer_zone(code="ZA", nom="ZA", polygone=_carre(9.70, 4.05), jours=[0], prix_plancher=3000, ville=a)
    creer_zone(code="ZB", nom="ZB", polygone=_carre(10.50, 3.80), jours=[1], prix_plancher=3000, ville=b)
    agent_a = Utilisateur.objects.create_user(telephone="+237650000001", role=Role.AGENT, ville=a)
    agent_b = Utilisateur.objects.create_user(telephone="+237650000002", role=Role.AGENT, ville=b)
    enroler_domicile(nom="ClientA", telephone="+237655000001", position=Point(9.705, 4.055),
                     precision_gps=5.0, agent=agent_a)
    enroler_domicile(nom="ClientB", telephone="+237655000002", position=Point(10.505, 3.805),
                     precision_gps=5.0, agent=agent_b)

    Utilisateur.objects.create_user(telephone="+237651000001", role=Role.SUPERVISEUR,
                                    password="ecocity", ville=a)
    client.post(URL_CONNEXION, {"telephone": "+237651000001", "password": "ecocity"})
    page = client.get(reverse("clients:liste"))
    assert page.status_code == 200
    assert b"ClientA" in page.content and b"ClientB" not in page.content
