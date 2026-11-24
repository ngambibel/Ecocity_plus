"""Tests : création de tricycle/collecteur, tricycle attitré, reprise à la planification, API agent.

Couvre la demande : barre de recherche mise à part, l'ajout d'un tricycle, d'un collecteur et
l'affectation d'un tricycle attitré, depuis le back-office gérant comme depuis l'app agent,
toujours cadrés à la ville.
"""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.urls import reverse
from rest_framework.test import APIClient

from apps.audit.models import Action, JournalAudit
from apps.comptes.models import Role, Utilisateur
from apps.comptes.services import creer_collecteur
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.flotte.models import Tricycle
from apps.flotte.services import affecter_tricycle_attitre, creer_tricycle
from apps.planification.models import Tournee
from apps.planification.services import affecter_collecteur
from apps.zones.models import Ville
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _carre(x0, y0, cote=0.02):
    return MultiPolygon(Polygon([(x0, y0), (x0 + cote, y0), (x0 + cote, y0 + cote), (x0, y0 + cote), (x0, y0)]))


@pytest.fixture
def ville_a():
    v = Ville.objects.create(code="AAA", nom="VilleA")
    creer_zone(code="ZA", nom="ZA", polygone=_carre(9.70, 4.05), jours=[0, 3], prix_plancher=3000, ville=v)
    return v


@pytest.fixture
def ville_b():
    v = Ville.objects.create(code="BBB", nom="VilleB")
    creer_zone(code="ZB", nom="ZB", polygone=_carre(10.50, 3.80), jours=[1, 4], prix_plancher=3000, ville=v)
    return v


# --- Services --------------------------------------------------------------------------------


def test_creer_tricycle_journalise(ville_a):
    t = creer_tricycle(ville=ville_a, code="TRI-9", immatriculation="LT-1")
    assert t.ville == ville_a and t.code == "TRI-9"
    assert JournalAudit.objects.filter(action=Action.CREATION_TRICYCLE, objet_id=str(t.pk)).exists()


def test_creer_tricycle_code_unique(ville_a):
    creer_tricycle(ville=ville_a, code="TRI-9")
    with pytest.raises(ErreurConflit):
        creer_tricycle(ville=ville_a, code="TRI-9")


def test_creer_tricycle_sans_ville_refuse():
    with pytest.raises(ErreurValidation):
        creer_tricycle(ville=None, code="TRI-9")


def test_affecter_tricycle_attitre_meme_ville_et_role(ville_a, ville_b):
    tri = creer_tricycle(ville=ville_a, code="TRI-1")
    col_a = creer_collecteur(ville=ville_a, telephone="+237670000001", nom="A", mot_de_passe="x7kLmQ2p")
    affecter_tricycle_attitre(tri, col_a)
    tri.refresh_from_db()
    assert tri.collecteur_attitre == col_a

    # Rôle non collecteur refusé.
    agent = Utilisateur.objects.create_user(telephone="+237670000050", role=Role.AGENT, ville=ville_a)
    with pytest.raises(ErreurValidation):
        affecter_tricycle_attitre(tri, agent)

    # Collecteur d'une autre ville refusé.
    col_b = creer_collecteur(ville=ville_b, telephone="+237670000002", nom="B", mot_de_passe="x7kLmQ2p")
    with pytest.raises(ErreurValidation):
        affecter_tricycle_attitre(tri, col_b)


def test_un_seul_tricycle_attitre_par_collecteur(ville_a):
    col = creer_collecteur(ville=ville_a, telephone="+237670000001", nom="A", mot_de_passe="x7kLmQ2p")
    t1 = creer_tricycle(ville=ville_a, code="TRI-1")
    t2 = creer_tricycle(ville=ville_a, code="TRI-2")
    affecter_tricycle_attitre(t1, col)
    affecter_tricycle_attitre(t2, col)  # doit libérer t1 (unicité)
    t1.refresh_from_db()
    t2.refresh_from_db()
    assert t1.collecteur_attitre is None
    assert t2.collecteur_attitre == col


def test_reprise_tricycle_attitre_a_la_planification(ville_a):
    col = creer_collecteur(ville=ville_a, telephone="+237670000001", nom="A", mot_de_passe="x7kLmQ2p")
    tri = creer_tricycle(ville=ville_a, code="TRI-1")
    affecter_tricycle_attitre(tri, col)
    zone = ville_a.zones.first()
    tournee = Tournee.objects.create(zone=zone, date=dt.date(2026, 3, 2))
    affecter_collecteur(tournee, col)
    tournee.refresh_from_db()
    assert tournee.collecteur == col
    assert tournee.tricycle == tri  # engin attitré repris automatiquement


# --- API agent (cadrée à la ville de l'agent) ------------------------------------------------


def test_api_agent_cree_tricycle_dans_sa_ville(ville_a):
    agent = Utilisateur.objects.create_user(telephone="+237671000001", role=Role.AGENT, ville=ville_a)
    api = APIClient()
    api.force_authenticate(agent)
    r = api.post(reverse("agent-tricycles"), {"code": "TRI-7"}, format="json")
    assert r.status_code == 201
    assert Tricycle.objects.get(code="TRI-7").ville == ville_a


def test_api_agent_sans_ville_refuse():
    agent = Utilisateur.objects.create_user(telephone="+237671000009", role=Role.AGENT, ville=None)
    api = APIClient()
    api.force_authenticate(agent)
    r = api.post(reverse("agent-tricycles"), {"code": "TRI-7"}, format="json")
    assert r.status_code == 400
    assert not Tricycle.objects.filter(code="TRI-7").exists()


def test_api_agent_role_exige(ville_a):
    client_ = Utilisateur.objects.create_user(telephone="+237671000002", role=Role.CLIENT, ville=ville_a)
    api = APIClient()
    api.force_authenticate(client_)
    assert api.post(reverse("agent-tricycles"), {"code": "TRI-7"}, format="json").status_code == 403


def test_api_agent_cree_collecteur_avec_tricycle_attitre(ville_a):
    agent = Utilisateur.objects.create_user(telephone="+237671000001", role=Role.AGENT, ville=ville_a)
    tri = creer_tricycle(ville=ville_a, code="TRI-3")
    api = APIClient()
    api.force_authenticate(agent)
    r = api.post(
        reverse("agent-collecteurs"),
        {"nom": "Jean", "telephone": "+237672000001", "mot_de_passe": "x7kLmQ2p", "tricycle_id": str(tri.pk)},
        format="json",
    )
    assert r.status_code == 201
    col = Utilisateur.objects.get(telephone="+237672000001")
    assert col.role == Role.COLLECTEUR and col.ville == ville_a
    tri.refresh_from_db()
    assert tri.collecteur_attitre == col


def test_api_agent_ne_peut_attitrer_tricycle_d_une_autre_ville(ville_a, ville_b):
    agent_a = Utilisateur.objects.create_user(telephone="+237671000001", role=Role.AGENT, ville=ville_a)
    tri_b = creer_tricycle(ville=ville_b, code="TRI-B")
    api = APIClient()
    api.force_authenticate(agent_a)
    r = api.post(
        reverse("agent-collecteurs"),
        {"nom": "Jean", "telephone": "+237672000002", "mot_de_passe": "x7kLmQ2p", "tricycle_id": str(tri_b.pk)},
        format="json",
    )
    assert r.status_code == 404  # tricycle invisible pour l'agent (autre ville)


# --- Back-office gérant (web) ----------------------------------------------------------------


def test_web_gerant_cree_tricycle(client, ville_a):
    sup = Utilisateur.objects.create_user(telephone="+237673000001", role=Role.SUPERVISEUR, ville=ville_a)
    client.force_login(sup)
    r = client.post(reverse("flotte_web:tricycle-nouveau"), {"code": "TRI-W", "immatriculation": ""})
    assert r.status_code == 302
    assert Tricycle.objects.get(code="TRI-W").ville == ville_a


def test_web_gerant_cree_collecteur_et_attitre(client, ville_a):
    sup = Utilisateur.objects.create_user(telephone="+237673000002", role=Role.SUPERVISEUR, ville=ville_a)
    tri = creer_tricycle(ville=ville_a, code="TRI-X")
    client.force_login(sup)
    r = client.post(reverse("flotte_web:collecteur-nouveau"), {
        "nom": "Paul", "telephone": "+237674000001", "mot_de_passe": "x7kLmQ2p", "tricycle": str(tri.pk),
    })
    assert r.status_code == 302
    col = Utilisateur.objects.get(telephone="+237674000001")
    assert col.role == Role.COLLECTEUR and col.ville == ville_a
    tri.refresh_from_db()
    assert tri.collecteur_attitre == col
