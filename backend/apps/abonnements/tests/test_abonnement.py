"""Tests des abonnements : période semi-ouverte, tarif figé, contrainte d'exclusion."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.db.backends.postgresql.psycopg_any import DateRange
from django.db.utils import IntegrityError

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.abonnements.services import creer_abonnement
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurValidation
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _domicile_avec_tarif(tarif=3000, plancher=3000):
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=plancher)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(
        domicile=dom, montant_mensuel=tarif, auteur=agent,
        applicable_a_partir_du=dt.date(2026, 1, 1),  # >= plancher -> validée
    )
    return dom


def test_creer_abonnement_fige_le_tarif_et_la_periode():
    dom = _domicile_avec_tarif(tarif=3000)
    abo = creer_abonnement(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    assert abo.tarif_mensuel == 3000 and abo.montant == 3000
    assert abo.periode.lower == dt.date(2026, 1, 6)   # lendemain du paiement
    assert abo.periode.upper == dt.date(2026, 2, 5)   # +30 jours, borne exclusive


def test_paiement_anticipe_enchaine_sans_jour_perdu():
    dom = _domicile_avec_tarif()
    abo1 = creer_abonnement(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    # Paiement anticipé pendant que abo1 court encore : début = fin de abo1.
    abo2 = creer_abonnement(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 20))
    assert abo2.periode.lower == abo1.periode.upper


def test_remise_appliquee_au_montant():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(
        domicile=dom, montant_mensuel=4000, auteur=agent, remise_pct=10,
        applicable_a_partir_du=dt.date(2026, 1, 1),
    )
    abo = creer_abonnement(domicile=dom, duree_mois=3, date_paiement=dt.date(2026, 1, 5))
    assert abo.tarif_mensuel == 4000
    assert abo.montant == round(4000 * 3 * 0.9 * 0.95)  # remise fiche 10 % × remise 3 mois 5 %


def test_sans_tarif_valide_refuse():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0], prix_plancher=3000)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    with pytest.raises(ErreurValidation):
        creer_abonnement(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))


def test_contrainte_exclusion_empeche_chevauchement():
    dom = _domicile_avec_tarif()
    Abonnement.objects.create(
        domicile=dom, client=dom.client, periode=DateRange(dt.date(2026, 1, 6), dt.date(2026, 2, 5)),
        montant=3000, tarif_mensuel=3000, duree_mois=1, statut=StatutAbonnement.ACTIF,
    )
    with pytest.raises(IntegrityError):
        Abonnement.objects.create(
            domicile=dom, client=dom.client, periode=DateRange(dt.date(2026, 1, 20), dt.date(2026, 2, 20)),
            montant=3000, tarif_mensuel=3000, duree_mois=1, statut=StatutAbonnement.ACTIF,
        )
