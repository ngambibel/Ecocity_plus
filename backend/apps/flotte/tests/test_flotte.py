"""Tests flotte : affectation tricycle, carburant, maintenance, panne (réaffectation/report)."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.audit.models import Action, JournalAudit
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.flotte.models import PlanMaintenance, StatutTricycle, Tricycle
from apps.flotte.services import (
    affecter_tricycle,
    declarer_panne,
    enregistrer_maintenance,
    enregistrer_plein,
    maintenances_dues,
)
from apps.planification.models import StatutCollecte, Tournee
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


_DECALAGE = {"Z1": 0.0, "Z2": 0.05, "Z3": 0.10}


def _zone(code="Z1"):
    d = _DECALAGE.get(code, 0.0)
    x, y = 9.70 + d, 4.05
    poly = MultiPolygon(Polygon([(x, y), (x + 0.01, y), (x + 0.01, y + 0.01), (x, y + 0.01), (x, y)]))
    return creer_zone(code=code, nom=code, polygone=poly, jours=[0, 3], prix_plancher=3000)


def _tricycle(code, zone=None):
    from apps.zones.services import ville_par_defaut

    ville = zone.ville if zone is not None else ville_par_defaut()
    return Tricycle.objects.create(code=code, zone=zone, km=1000, ville=ville)


def test_affecter_tricycle_et_journalise():
    zone = _zone()
    t = Tournee.objects.create(zone=zone, date=dt.date(2026, 2, 2))
    tri = _tricycle("TRI-1", zone)
    affecter_tricycle(t, tri, acteur=None)
    t.refresh_from_db()
    assert t.tricycle == tri
    assert JournalAudit.objects.filter(action=Action.REAFFECTATION, objet_id=str(t.pk)).exists()


def test_affecter_tricycle_indisponible_refuse():
    zone = _zone()
    t = Tournee.objects.create(zone=zone, date=dt.date(2026, 2, 2))
    tri = _tricycle("TRI-1", zone)
    tri.statut = StatutTricycle.EN_PANNE
    tri.save()
    with pytest.raises(ErreurValidation):
        affecter_tricycle(t, tri)


def test_affecter_tricycle_conflit_autre_zone_meme_jour():
    z1, z2 = _zone("Z1"), _zone("Z2")
    tri = _tricycle("TRI-1")
    jour = dt.date(2026, 2, 2)
    affecter_tricycle(Tournee.objects.create(zone=z1, date=jour), tri)
    with pytest.raises(ErreurConflit):
        affecter_tricycle(Tournee.objects.create(zone=z2, date=jour), tri)


def test_plein_met_a_jour_le_km():
    tri = _tricycle("TRI-1")
    enregistrer_plein(tri, litres=5, cout=3000, km=1200)
    tri.refresh_from_db()
    assert tri.km == 1200


def test_maintenance_remet_disponible():
    tri = _tricycle("TRI-1")
    tri.statut = StatutTricycle.MAINTENANCE
    tri.save()
    enregistrer_maintenance(tri, type="vidange", cout=5000, km=1500)
    tri.refresh_from_db()
    assert tri.statut == StatutTricycle.DISPONIBLE
    assert tri.km == 1500


def _tournee_avec_collecte(zone):
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    c = next(x for x in collectes if x.statut == StatutCollecte.PLANIFIEE)
    return c.tournee, c


def test_panne_reaffecte_si_secours_disponible():
    zone = _zone()
    tournee, _c = _tournee_avec_collecte(zone)
    en_panne = _tricycle("TRI-1", zone)
    secours = _tricycle("TRI-2", zone)
    affecter_tricycle(tournee, en_panne)

    r = declarer_panne(en_panne, description="crevaison", tournee=tournee)
    assert r["mesure"] == "reaffectee" and r["cible"] == "TRI-2"
    tournee.refresh_from_db()
    assert tournee.tricycle == secours
    en_panne.refresh_from_db()
    assert en_panne.statut == StatutTricycle.EN_PANNE


def test_panne_reporte_au_dimanche_sans_secours():
    zone = _zone()
    tournee, collecte = _tournee_avec_collecte(zone)
    tri = _tricycle("TRI-1", zone)
    affecter_tricycle(tournee, tri)

    r = declarer_panne(tri, description="moteur", tournee=tournee)
    assert r["mesure"] == "reportee"
    collecte.refresh_from_db()
    assert collecte.date_effective.weekday() == 6  # déplacée un dimanche
    assert collecte.tournee != tournee


def test_maintenances_dues_sur_seuil_km():
    tri = _tricycle("TRI-1")
    tri.km = 6000
    tri.save()
    PlanMaintenance.objects.create(tricycle=tri, libelle="Révision", seuil_km=5000)
    dues = maintenances_dues()
    assert any(d["tricycle"] == tri for d in dues)
    # Après maintenance au km courant, le plan n'est plus dû.
    enregistrer_maintenance(tri, type="révision", cout=10000, km=6000,
                            plan=PlanMaintenance.objects.get(tricycle=tri))
    assert maintenances_dues() == []
