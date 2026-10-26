"""Tests de l'affectation d'un collecteur aux tournées et de la charge/capacité (§4)."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.audit.models import Action, JournalAudit
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.planification.models import StatutCollecte, StatutTournee
from apps.planification.services import (
    affecter_collecteur,
    arrets_actifs,
    capacite_depassee,
    retirer_collecteur,
    souscrire,
)
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

PAIEMENT = dt.date(2026, 1, 5)  # zones jours lun(0)+jeu(3) : 1er arrêt = lundi 05/01... en fait 05/01 est lundi


def _poly(x0, y0):
    return MultiPolygon(Polygon([(x0, y0), (x0 + 0.01, y0), (x0 + 0.01, y0 + 0.01), (x0, y0 + 0.01), (x0, y0)]))


def _domicile_abonne(code, x0, y0, *, seq, cap=50):
    creer_zone(code=code, nom=code, polygone=_poly(x0, y0), jours=[0, 3], prix_plancher=3000, capacite_cible=cap)
    agent = Utilisateur.objects.create_user(telephone=f"+237{600000000 + seq}", role=Role.AGENT)
    dom = enroler_domicile(
        nom=f"Client {code}", telephone=f"+237{650000000 + seq}",
        position=Point(x0 + 0.005, y0 + 0.005), precision_gps=5.0,
    )
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=PAIEMENT)
    return next(c for c in collectes if c.statut == StatutCollecte.PLANIFIEE).tournee


@pytest.fixture
def collecteur():
    return Utilisateur.objects.create_user(telephone="+237600000100", role=Role.COLLECTEUR, nom="Jo")


def test_affecter_collecteur_et_journalise(collecteur):
    tournee = _domicile_abonne("111", 9.70, 4.05, seq=1)
    affecter_collecteur(tournee, collecteur)
    tournee.refresh_from_db()
    assert tournee.collecteur == collecteur
    assert JournalAudit.objects.filter(action=Action.REAFFECTATION, objet_id=str(tournee.pk)).exists()


def test_affecter_refuse_non_collecteur(collecteur):
    tournee = _domicile_abonne("111", 9.70, 4.05, seq=1)
    agent = Utilisateur.objects.create_user(telephone="+237600000200", role=Role.AGENT)
    with pytest.raises(ErreurValidation):
        affecter_collecteur(tournee, agent)


def test_affecter_refuse_collecteur_desactive():
    tournee = _domicile_abonne("111", 9.70, 4.05, seq=1)
    inactif = Utilisateur.objects.create_user(telephone="+237600000300", role=Role.COLLECTEUR, is_active=False)
    with pytest.raises(ErreurValidation):
        affecter_collecteur(tournee, inactif)


def test_affecter_refuse_tournee_cloturee(collecteur):
    tournee = _domicile_abonne("111", 9.70, 4.05, seq=1)
    tournee.statut = StatutTournee.CLOTUREE
    tournee.save(update_fields=["statut"])
    with pytest.raises(ErreurConflit):
        affecter_collecteur(tournee, collecteur)


def test_conflit_deux_zones_meme_jour(collecteur):
    t1 = _domicile_abonne("111", 9.70, 4.05, seq=1)
    t2 = _domicile_abonne("222", 9.80, 4.05, seq=2)  # zone disjointe, mêmes jours → même date de tournée
    assert t1.date == t2.date and t1.zone_id != t2.zone_id
    affecter_collecteur(t1, collecteur)
    with pytest.raises(ErreurConflit):
        affecter_collecteur(t2, collecteur)


def test_retirer_collecteur(collecteur):
    tournee = _domicile_abonne("111", 9.70, 4.05, seq=1)
    affecter_collecteur(tournee, collecteur)
    retirer_collecteur(tournee)
    tournee.refresh_from_db()
    assert tournee.collecteur is None


def test_arrets_actifs_et_capacite():
    tournee = _domicile_abonne("111", 9.70, 4.05, seq=1, cap=50)
    n = arrets_actifs(tournee)
    assert n >= 1
    assert capacite_depassee(3, 2) is True
    assert capacite_depassee(2, 2) is False
    assert capacite_depassee(5, 0) is False  # capacité non renseignée
