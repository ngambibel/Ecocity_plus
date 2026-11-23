"""Tests Étape 9.2 : signalement d'absence (client) + traitement back-office (appliquer/annuler)."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.urls import reverse
from rest_framework.test import APIClient

from apps.clients.models import Absence
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import aujourdhui
from apps.planification.models import CollectePlanifiee, StatutCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _session_gerant(client, db):
    """Session gérant (administrateur global) : le back-office exige désormais une connexion."""
    from apps.comptes.models import Role, Utilisateur

    client.force_login(Utilisateur.objects.create_user(telephone="+237600009000", role=Role.ADMINISTRATEUR))


def _domicile(tel="+237655000111"):
    from apps.zones.models import Zone
    if not Zone.objects.filter(code="Z1").exists():
        poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
        creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone=f"+23761{tel[-7:]}", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    return dom


def _compte_client(tel):
    user = Utilisateur.objects.create_user(telephone=tel, role=Role.CLIENT, password="x")
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def test_client_signale_une_absence_non_appliquee():
    dom = _domicile("+237655000111")
    api = _compte_client("+237655000111")
    r = api.post("/api/v1/moi/absences/", {
        "domicile_id": str(dom.pk), "debut": "2026-02-02", "fin": "2026-02-09", "motif": "Voyage",
    }, format="json")
    assert r.status_code == 201
    absence = Absence.objects.get()
    assert absence.confirmee is False and absence.annulee is False


def test_client_ne_signale_pas_pour_un_autre():
    dom = _domicile("+237655000111")
    api = _compte_client("+237655000222")  # autre compte
    r = api.post("/api/v1/moi/absences/", {"domicile_id": str(dom.pk), "debut": "2026-02-02", "fin": "2026-02-09"}, format="json")
    assert r.status_code == 404
    assert Absence.objects.count() == 0


def test_backoffice_applique_un_signalement(client):
    Utilisateur.objects.create_user(telephone="+237600000000", role=Role.ADMINISTRATEUR, nom="Admin")
    dom = _domicile("+237655000111")
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=aujourdhui())
    c = next(x for x in collectes if x.statut == StatutCollecte.PLANIFIEE)
    absence = Absence.objects.create(
        domicile=dom, debut=c.date_effective, fin=c.date_effective, motif="Voyage", confirmee=False
    )

    r = client.post(reverse("clients:absence-appliquer", args=[absence.pk]))
    assert r.status_code == 302
    absence.refresh_from_db()
    assert absence.confirmee is True
    # generer_programme supprime/recrée les collectes : on filtre par date, pas par pk.
    collectes_jour = CollectePlanifiee.objects.filter(domicile=dom, date_effective=c.date_effective)
    assert collectes_jour.filter(statut=StatutCollecte.RETIREE_ABSENCE).exists()
    assert not collectes_jour.filter(statut=StatutCollecte.PLANIFIEE).exists()


def test_backoffice_annule_restaure(client):
    Utilisateur.objects.create_user(telephone="+237600000000", role=Role.ADMINISTRATEUR, nom="Admin")
    dom = _domicile("+237655000111")
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=aujourdhui())
    c = next(x for x in collectes if x.statut == StatutCollecte.PLANIFIEE)
    absence = Absence.objects.create(domicile=dom, debut=c.date_effective, fin=c.date_effective, confirmee=False)
    client.post(reverse("clients:absence-appliquer", args=[absence.pk]))

    r = client.post(reverse("clients:absence-annuler", args=[absence.pk]))
    assert r.status_code == 302
    absence.refresh_from_db()
    assert absence.annulee is True
    collectes_jour = CollectePlanifiee.objects.filter(domicile=dom, date_effective=c.date_effective)
    assert collectes_jour.filter(statut=StatutCollecte.PLANIFIEE).exists()
    assert not collectes_jour.filter(statut=StatutCollecte.RETIREE_ABSENCE).exists()


def test_ecran_absences_200(client):
    assert client.get(reverse("clients:absences")).status_code == 200
