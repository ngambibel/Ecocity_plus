"""Tests du cloisonnement multi-ville (Étape 10).

Vérifie que chaque acteur ne voit que les données de SA ville :
- `acces_global` / `restreindre` (socle) ;
- l'enrôlement hérite la ville de l'agent et résout la zone dans cette ville ;
- le back-office (liste clients, fiche) est cloisonné ; l'accès croisé par pk → 404 ;
- l'API superviseur (décisions d'absence) ne renvoie que la ville de l'acteur.
"""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse
from rest_framework.test import APIClient

from apps.clients.models import Client
from apps.clients.services import attribuer_qr, enroler_domicile
from apps.collectes.models import StatutPassage
from apps.collectes.services import declarer_incident, prendre_service
from apps.comptes.acces import acces_global, restreindre, ville_de
from apps.comptes.models import Role, Utilisateur
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.models import Ville
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _carre(x0, y0, cote=0.02):
    p = Polygon([(x0, y0), (x0 + cote, y0), (x0 + cote, y0 + cote), (x0, y0 + cote), (x0, y0)])
    return MultiPolygon(p)


@pytest.fixture
def deux_villes():
    """Deux villes avec chacune une zone, un agent, un superviseur et un collecteur."""
    a = Ville.objects.create(code="AAA", nom="VilleA")
    b = Ville.objects.create(code="BBB", nom="VilleB")
    # Zones géographiquement disjointes.
    zone_a = creer_zone(code="ZA", nom="ZA", polygone=_carre(9.70, 4.05), jours=[0, 3], prix_plancher=3000, ville=a)
    zone_b = creer_zone(code="ZB", nom="ZB", polygone=_carre(10.50, 3.80), jours=[1, 4], prix_plancher=3000, ville=b)
    acteurs = {}
    for cle, ville, tel in [("a", a, "1"), ("b", b, "2")]:
        acteurs[f"agent_{cle}"] = Utilisateur.objects.create_user(
            telephone=f"+23765000000{tel}", role=Role.AGENT, ville=ville
        )
        acteurs[f"sup_{cle}"] = Utilisateur.objects.create_user(
            telephone=f"+23765000010{tel}", role=Role.SUPERVISEUR, ville=ville
        )
        acteurs[f"col_{cle}"] = Utilisateur.objects.create_user(
            telephone=f"+23765000020{tel}", role=Role.COLLECTEUR, ville=ville
        )
    return {"a": a, "b": b, "zone_a": zone_a, "zone_b": zone_b, **acteurs}


def test_acces_global_selon_role(deux_villes):
    admin = Utilisateur.objects.create_user(telephone="+237600000099", role=Role.ADMINISTRATEUR)
    assert acces_global(admin) is True
    assert acces_global(None) is False  # visiteur non authentifié = aucun accès (connexion exigée)
    assert acces_global(deux_villes["sup_a"]) is False
    assert ville_de(admin) is None
    assert ville_de(deux_villes["sup_a"]) == deux_villes["a"]


def test_enroler_herite_ville_de_l_agent(deux_villes):
    dom = enroler_domicile(
        nom="Awa", telephone="+237655111222", position=Point(9.705, 4.055),
        precision_gps=5.0, agent=deux_villes["agent_a"],
    )
    assert dom.client.ville == deux_villes["a"]
    assert dom.zone == deux_villes["zone_a"]  # zone résolue dans la ville de l'agent


def test_restreindre_clients_par_ville(deux_villes):
    enroler_domicile(nom="A", telephone="+237655000001", position=Point(9.705, 4.055),
                     precision_gps=5.0, agent=deux_villes["agent_a"])
    enroler_domicile(nom="B", telephone="+237655000002", position=Point(10.505, 3.805),
                     precision_gps=5.0, agent=deux_villes["agent_b"])
    vus_a = restreindre(Client.objects.all(), deux_villes["sup_a"], chemin="ville")
    assert [c.nom for c in vus_a] == ["A"]
    vus_admin = restreindre(
        Client.objects.all(),
        Utilisateur.objects.create_user(telephone="+237600000098", role=Role.ADMINISTRATEUR),
        chemin="ville",
    )
    assert vus_admin.count() == 2


def test_backoffice_clients_liste_et_fiche_cloisonnees(client, deux_villes):
    dom_a = enroler_domicile(nom="ClientA", telephone="+237655000001", position=Point(9.705, 4.055),
                             precision_gps=5.0, agent=deux_villes["agent_a"])
    dom_b = enroler_domicile(nom="ClientB", telephone="+237655000002", position=Point(10.505, 3.805),
                             precision_gps=5.0, agent=deux_villes["agent_b"])

    client.force_login(deux_villes["sup_a"])
    page = client.get(reverse("clients:liste"))
    assert page.status_code == 200
    assert b"ClientA" in page.content and b"ClientB" not in page.content

    # La fiche de la ville A est visible, celle de la ville B renvoie 404.
    assert client.get(reverse("clients:fiche", args=[dom_a.client.pk])).status_code == 200
    assert client.get(reverse("clients:fiche", args=[dom_b.client.pk])).status_code == 404


def _creer_decision_absence(villes, cle, agent, collecteur, position):
    """Souscrit un domicile et y déclare un incident « client absent » → décision en attente."""
    dom = enroler_domicile(
        nom=f"Abs{cle}", telephone=f"+2376559999{cle}", position=position,
        precision_gps=5.0, agent=agent,
    )
    attribuer_qr(dom)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    collecte = next(c for c in collectes if c.statut == StatutCollecte.PLANIFIEE)
    collecte.tournee.collecteur = collecteur
    collecte.tournee.save(update_fields=["collecteur"])
    prendre_service(tournee=collecte.tournee, collecteur=collecteur, km_depart=1000,
                    checklist={"pneus": True, "freins": True, "bache": True})
    horo = dt.datetime(collecte.date_effective.year, collecte.date_effective.month,
                       collecte.date_effective.day, 8, 0, tzinfo=dt.UTC)
    _passage, decision = declarer_incident(
        collecte, collecteur=collecteur, identifiant=f"inc-{cle}",
        horodatage_appareil=horo, position=dom.position,
        statut=StatutPassage.CLIENT_ABSENT, photo="demo/absent.jpg",
    )
    return decision


def test_api_decisions_absence_cloisonnee_par_ville(deux_villes):
    dec_a = _creer_decision_absence(deux_villes, "1", deux_villes["agent_a"],
                                    deux_villes["col_a"], Point(9.705, 4.055))
    _creer_decision_absence(deux_villes, "2", deux_villes["agent_b"],
                            deux_villes["col_b"], Point(10.505, 3.805))

    api = APIClient()
    api.force_authenticate(deux_villes["sup_a"])
    resp = api.get(reverse("collectes_api:decisions-absence"))
    assert resp.status_code == 200
    ids = {d["decision_id"] for d in resp.data}
    assert ids == {str(dec_a.pk)}  # le superviseur de A ne voit que la décision de A
