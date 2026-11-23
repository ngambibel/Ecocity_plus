"""Tests des agrégats : revenu par collecte, imputation des coûts, marge, rollups, idempotence."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.db.models import Count

from apps.clients.services import enroler_domicile
from apps.collectes.models import PriseService
from apps.comptes.models import Role, Utilisateur
from apps.flotte.models import PleinCarburant, Tricycle
from apps.flotte.services import affecter_tricycle
from apps.planification.models import StatutCollecte, Tournee
from apps.planification.services import souscrire
from apps.rapports.models import FaitTourneeJour, FaitTricycleMois, FaitZoneJour, FaitZoneMois
from apps.rapports.services import calculer_faits_jour, calculer_faits_mois
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture
def journee():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    zone = creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    collecteur = Utilisateur.objects.create_user(telephone="+237600000010", role=Role.COLLECTEUR)
    for i, tel in enumerate(["+237655000111", "+237655000222"]):
        dom = enroler_domicile(nom=f"C{i}", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
        proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
        souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))

    # Tournée du jour avec deux arrêts.
    t = Tournee.objects.annotate(n=Count("collectes")).filter(n__gte=2).order_by("date").first()
    for c in t.collectes.filter(statut=StatutCollecte.PLANIFIEE):
        c.statut = StatutCollecte.EFFECTUEE
        c.save(update_fields=["statut"])

    tri = Tricycle.objects.create(code="TRI-1", zone=zone, km=1000, ville=zone.ville)
    affecter_tricycle(t, tri)
    PriseService.objects.create(tournee=t, collecteur=collecteur, km_depart=1000, km_arrivee=1040)
    PleinCarburant.objects.create(tricycle=tri, date=t.date, litres=5, cout=3000, km=1040)
    return {"zone": zone, "tournee": t, "jour": t.date, "tricycle": tri}


def test_faits_jour_revenu_couts_marge(journee):
    jour = journee["jour"]
    calculer_faits_jour(jour)

    fait = FaitTourneeJour.objects.get(tournee=journee["tournee"])
    assert fait.n_effectuees == 2
    assert fait.revenu == 6000           # 2 collectes × (3000 / 1 réelle)
    assert fait.cout_carburant == 3000
    assert fait.km == 40
    assert fait.cout_total == 3000       # carburant seul (amortissement 0, salaire 0)
    assert fait.marge == 3000

    zj = FaitZoneJour.objects.get(zone=journee["zone"], date=jour)
    assert zj.revenu == 6000 and zj.cout_total == 3000 and zj.marge == 3000


def test_faits_jour_idempotent(journee):
    jour = journee["jour"]
    calculer_faits_jour(jour)
    calculer_faits_jour(jour)  # rejeu
    assert FaitTourneeJour.objects.filter(date=jour).count() == 1
    assert FaitZoneJour.objects.filter(date=jour).count() == 1


def test_rollups_mensuels(journee):
    jour = journee["jour"]
    calculer_faits_jour(jour)
    calculer_faits_mois(jour.year, jour.month)

    zm = FaitZoneMois.objects.get(zone=journee["zone"], annee=jour.year, mois=jour.month)
    assert zm.revenu == 6000 and zm.marge == 3000

    tm = FaitTricycleMois.objects.get(tricycle=journee["tricycle"], annee=jour.year, mois=jour.month)
    assert tm.km == 40 and tm.litres == 5 and tm.cout_carburant == 3000
    assert tm.cout_par_km == round(3000 / 40, 1)
