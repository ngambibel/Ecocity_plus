"""Tests : enrôlement agent (API) et auto-inscription prospect (page publique)."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.clients.models import Domicile, StatutCycleVie, StatutQr
from apps.clients.services import inscrire_prospect
from apps.comptes.models import Role, Utilisateur
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

URL_AGENT = "/api/v1/agent/enroler/"


@pytest.fixture(autouse=True)
def _vider_cache():
    """Remet à zéro les compteurs de throttle (cache Redis partagé) entre tests."""
    from django.core.cache import cache

    cache.clear()
    yield


@pytest.fixture
def zone():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    return creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)


def _api(role):
    user = Utilisateur.objects.create_user(telephone="+237699000001", role=role, password="x")
    c = APIClient()
    c.force_authenticate(user=user)
    return c


# --- Enrôlement agent ---------------------------------------------------------

def test_agent_enrole_un_domicile_avec_qr(zone):
    api = _api(Role.AGENT)
    r = api.post(URL_AGENT, {
        "nom": "Awa Mballa", "telephone": "+237655000111",
        "lat": 4.055, "lng": 9.705, "precision": 5, "repere": "Villa 7",
        "nb_personnes": 4, "volume": "moyen", "montant_mensuel": 4000,
    }, format="json")
    assert r.status_code == 201
    assert r.data["zone"] == "Z1" and r.data["hors_zone"] is False
    assert r.data["qr_jeton"]
    dom = Domicile.objects.get()
    assert dom.statut == StatutCycleVie.PROSPECT
    assert dom.qr_codes.filter(statut=StatutQr.ATTRIBUE).exists()


def test_agent_telecharge_la_fiche_qr_en_pdf(zone):
    """L'agent télécharge la fiche PDF du QR du domicile enrôlé (même rendu que le dashboard)."""
    from apps.zones.services import ville_par_defaut

    agent = Utilisateur.objects.create_user(
        telephone="+237699000001", role=Role.AGENT, password="x", ville=ville_par_defaut()
    )
    api = APIClient()
    api.force_authenticate(user=agent)
    r = api.post(URL_AGENT, {
        "nom": "Awa Mballa", "telephone": "+237655000111",
        "lat": 4.055, "lng": 9.705, "precision": 5,
    }, format="json")
    assert r.status_code == 201
    assert r.data["qr_pdf"] == f"/api/v1/agent/domiciles/{r.data['domicile_id']}/qr.pdf"

    pdf = api.get(r.data["qr_pdf"])
    assert pdf.status_code == 200
    assert pdf["Content-Type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"


def test_agent_ne_telecharge_pas_le_qr_d_une_autre_ville():
    """Cloisonnement : un agent ne télécharge pas le QR d'un domicile d'une autre ville (404)."""
    from apps.clients.services import enroler_domicile
    from apps.zones.models import Ville
    from apps.zones.services import creer_zone

    va, vb = Ville.objects.create(code="AAA", nom="A"), Ville.objects.create(code="BBB", nom="B")
    creer_zone(code="ZA", nom="ZA", polygone=MultiPolygon(Polygon(
        [(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)])),
        jours=[0], prix_plancher=3000, ville=va)
    agent_a = Utilisateur.objects.create_user(telephone="+237699000001", role=Role.AGENT, ville=va)
    agent_b = Utilisateur.objects.create_user(telephone="+237699000002", role=Role.AGENT, ville=vb)
    dom_a = enroler_domicile(nom="A", telephone="+237655000111", position=Point(9.705, 4.055),
                             precision_gps=5.0, agent=agent_a)

    api = APIClient()
    api.force_authenticate(user=agent_b)  # agent de la ville B
    assert api.get(f"/api/v1/agent/domiciles/{dom_a.pk}/qr.pdf").status_code == 404


def test_agent_precision_insuffisante_refuse(zone):
    api = _api(Role.AGENT)
    r = api.post(URL_AGENT, {
        "nom": "X", "telephone": "+237655000111", "lat": 4.055, "lng": 9.705, "precision": 40,
    }, format="json")
    assert r.status_code == 400
    assert Domicile.objects.count() == 0


def test_enroler_reserve_a_l_agent(zone):
    api = _api(Role.COLLECTEUR)  # mauvais rôle
    r = api.post(URL_AGENT, {"nom": "X", "telephone": "+237655000111", "lat": 4.055, "lng": 9.705, "precision": 5}, format="json")
    assert r.status_code == 403


# --- Inscription prospect (public) -------------------------------------------

def test_inscrire_prospect_cree_client_et_domicile(zone):
    dom = inscrire_prospect(
        nom="Jean Njoya", telephone="+237690000000", position=Point(9.705, 4.055), repere="Rue 4"
    )
    assert dom.statut == StatutCycleVie.PROSPECT
    assert dom.zone == zone
    assert dom.precision_gps is None  # approximatif, à confirmer
    assert dom.client.nom == "Jean Njoya"


def test_page_publique_rejoindre_cree_un_prospect(client, zone):
    assert client.get("/gestion/rejoindre/").status_code == 200
    r = client.post("/gestion/rejoindre/", {
        "nom": "Rosine Kamga", "telephone": "+237691112233", "email": "r@k.cm",
        "repere": "Carrefour", "volume": "gros", "nb_personnes": 6, "lat": "4.055", "lng": "9.705",
    })
    assert r.status_code == 200
    assert b"Merci" in r.content
    dom = Domicile.objects.get(client__telephone="+237691112233")
    assert dom.statut == StatutCycleVie.PROSPECT


def test_page_publique_telephone_invalide_affiche_erreur(client, zone):
    r = client.post("/gestion/rejoindre/", {"nom": "X", "telephone": "pas-un-numero", "lat": "4.05", "lng": "9.70"})
    assert r.status_code == 200
    assert Domicile.objects.count() == 0


# --- Auto-inscription mobile (compte client + prospect + notif admins) --------

URL_INSCRIPTION = "/api/v1/moi/inscription/"


def _corps_inscription(**extra):
    base = {
        "nom": "Nina Eyenga", "telephone": "+237698223344",
        "mot_de_passe": "EcoCity2026", "lat": 4.055, "lng": 9.705,
        "repere": "Face pharmacie",
    }
    base.update(extra)
    return base


def test_inscription_cree_compte_prospect_et_notifie_admin(zone):
    from apps.notifications.models import Evenement, NotificationInterne

    admin = Utilisateur.objects.create_user(
        telephone="+237600000000", role=Role.ADMINISTRATEUR, password="x"
    )
    r = APIClient().post(URL_INSCRIPTION, _corps_inscription(), format="json")
    assert r.status_code == 201
    assert r.data["zone"] == "Z1" and r.data["statut"] == "prospect"

    compte = Utilisateur.objects.get(telephone="+237698223344")
    assert compte.role == Role.CLIENT and compte.check_password("EcoCity2026")
    dom = Domicile.objects.get(client__telephone="+237698223344")
    assert dom.statut == StatutCycleVie.PROSPECT

    notif = NotificationInterne.objects.filter(destinataire=admin).get()
    assert notif.evenement == Evenement.PROSPECT_INSCRIT
    assert "Nina Eyenga" in notif.titre and notif.lien.startswith("/gestion/clients/")
    assert notif.lue is False


def test_inscription_refuse_un_compte_existant(zone):
    Utilisateur.objects.create_user(telephone="+237698223344", role=Role.CLIENT, password="x")
    r = APIClient().post(URL_INSCRIPTION, _corps_inscription(), format="json")
    assert r.status_code == 400
    # Aucun domicile prospect créé puisque le compte existe déjà.
    assert Domicile.objects.filter(client__telephone="+237698223344").count() == 0


def test_inscription_refuse_mot_de_passe_faible(zone):
    r = APIClient().post(URL_INSCRIPTION, _corps_inscription(mot_de_passe="123"), format="json")
    assert r.status_code == 400
    assert Utilisateur.objects.filter(telephone="+237698223344").count() == 0


def test_inscription_champs_requis(zone):
    r = APIClient().post(URL_INSCRIPTION, {"nom": "X"}, format="json")
    assert r.status_code == 400
