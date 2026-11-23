"""Tests Étape 9 : remises multi-mois (3/6 mois) et parrainage (un mois offert au parrain)."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.abonnements.models import Avoir
from apps.abonnements.services import creer_abonnement, montant_theorique
from apps.clients.models import Client
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.paiements.services import montant_du
from apps.planification.services import souscrire
from apps.tarification.services import fiche_en_vigueur, proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _domicile(tarif=3000, tel="+237655000111", remise=0):
    from apps.zones.models import Zone
    if not Zone.objects.filter(code="Z1").exists():
        poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
        creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=tarif)
    agent = Utilisateur.objects.create_user(telephone=f"+23761{tel[-7:]}", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=tarif, auteur=agent, remise_pct=remise,
                   applicable_a_partir_du=dt.date(2026, 1, 1))
    return dom


def test_remise_multi_mois_3_et_6():
    dom = _domicile(tarif=3000)
    fiche = fiche_en_vigueur(dom)
    assert montant_theorique(fiche, 1) == 3000
    assert montant_theorique(fiche, 3) == round(3000 * 3 * 0.95)   # 8 550
    assert montant_theorique(fiche, 6) == round(3000 * 6 * 0.90)   # 16 200


def test_remise_duree_se_cumule_avec_remise_fiche():
    dom = _domicile(tarif=4000, remise=10)
    fiche = fiche_en_vigueur(dom)
    # 4000×6 × 0,90 (fiche) × 0,90 (6 mois).
    assert montant_theorique(fiche, 6) == round(4000 * 6 * 0.90 * 0.90)


def test_creer_abonnement_applique_la_remise_duree():
    dom = _domicile(tarif=3000)
    abo = creer_abonnement(domicile=dom, duree_mois=3, date_paiement=dt.date(2026, 1, 5))
    assert abo.montant == round(3000 * 3 * 0.95)
    assert abo.tarif_mensuel == 3000


def test_montant_du_mobile_applique_la_remise_duree():
    dom = _domicile(tarif=3000)
    assert montant_du(dom, 6) == round(3000 * 6 * 0.90)


def test_parrainage_offre_un_mois_au_parrain_une_seule_fois():
    from apps.zones.services import ville_par_defaut

    parrain = Client.objects.create(
        nom="Parrain", telephone="+237600111222", ville=ville_par_defaut()
    )
    dom = _domicile(tarif=3000)
    dom.client.parrain = parrain
    dom.client.save(update_fields=["parrain"])

    souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    avoirs = Avoir.objects.filter(client=parrain)
    assert avoirs.count() == 1
    assert avoirs.first().montant == 3000  # un mois au tarif figé

    # Renouvellement : pas de nouvelle récompense.
    souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 20))
    assert Avoir.objects.filter(client=parrain).count() == 1


def test_pas_de_parrain_pas_d_avoir():
    dom = _domicile(tarif=3000)
    souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    assert Avoir.objects.count() == 0
