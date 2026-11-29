"""Tests des relances : J-5/J-2/J0, avis de suspension, unicité (idempotence)."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.abonnements.models import Relance, TypeRelance
from apps.abonnements.relances import traiter_relances
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture
def abonnement():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    abo, _ = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    return abo


def test_rappels_j5_j2_j0(abonnement):
    fin = abonnement.fin
    assert traiter_relances(aujourd=fin - dt.timedelta(days=5))["j5"] == 1
    assert traiter_relances(aujourd=fin - dt.timedelta(days=2))["j2"] == 1
    assert traiter_relances(aujourd=fin)["j0"] == 1
    types = set(abonnement.relances.values_list("type", flat=True))
    assert {TypeRelance.J5, TypeRelance.J2, TypeRelance.J0} <= types


def test_rappel_chaque_jour_pendant_les_7_derniers_jours(abonnement):
    """Un rappel par jour pendant les 7 derniers jours (J-7 … J-1) puis le jour J (J0)."""
    fin = abonnement.fin
    attendus = {
        7: "j7", 6: "j6", 5: "j5", 4: "j4", 3: "j3", 2: "j2", 1: "j1", 0: "j0",
    }
    for jours, type_ in attendus.items():
        compteur = traiter_relances(aujourd=fin - dt.timedelta(days=jours))
        assert compteur[type_] == 1, f"J-{jours} devrait envoyer {type_}"
    # Huit rappels distincts, un par jour, sans doublon.
    types = set(abonnement.relances.values_list("type", flat=True))
    assert types == set(attendus.values())
    assert abonnement.relances.count() == 8


def test_relance_unique_meme_si_rejouee(abonnement):
    jour = abonnement.fin - dt.timedelta(days=5)
    assert traiter_relances(aujourd=jour)["j5"] == 1
    assert traiter_relances(aujourd=jour)["j5"] == 0  # rejeu : aucune nouvelle relance
    assert Relance.objects.filter(abonnement=abonnement, type=TypeRelance.J5).count() == 1


def test_avis_de_suspension_apres_la_grace(abonnement):
    # 3 jours après l'expiration, sans renouvellement : avis de suspension.
    compteur = traiter_relances(aujourd=abonnement.fin + dt.timedelta(days=3))
    assert compteur["suspension"] == 1
    assert Relance.objects.filter(abonnement=abonnement, type=TypeRelance.SUSPENSION).exists()


def test_aucune_relance_hors_echeance(abonnement):
    # À J-10, hors de la fenêtre des 7 derniers jours : aucun rappel.
    compteur = traiter_relances(aujourd=abonnement.fin - dt.timedelta(days=10))
    assert all(v == 0 for v in compteur.values())
    assert Relance.objects.count() == 0
