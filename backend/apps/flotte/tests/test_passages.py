"""Tests des passages de tricycle → jours de zone → programme client (+ push).

Un tricycle couvre plusieurs zones, chacune avec ses jours ; les jours d'une zone sont l'union
des passages des tricycles ; modifier les passages recalcule le programme des abonnements actifs
et notifie les clients.
"""

import datetime as dt
import itertools

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurConflit
from apps.flotte.services import definir_passages_tricycle
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.models import Zone
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

_compteur = itertools.count(1)


def _tel_agent() -> str:
    return f"+2376991{next(_compteur):05d}"


def _poly(x, y):
    return MultiPolygon(Polygon([(x, y), (x + 0.02, y), (x + 0.02, y + 0.02), (x, y + 0.02), (x, y)]))


def _zone(code, x=9.70, y=4.05, jours=None):
    if not Zone.objects.filter(code=code).exists():
        creer_zone(code=code, nom=f"Z{code}", polygone=_poly(x, y), jours=jours or [], prix_plancher=3000)
    return Zone.objects.get(code=code)


def _tricycle(ville, code="T1"):
    from apps.flotte.services import creer_tricycle

    return creer_tricycle(ville=ville, code=code)


def _abonnement_dans(zone, tel="+237655000900"):
    """Domicile + abonnement actif dans `zone` (le domicile tombe dans le polygone de la zone)."""
    agent = Utilisateur.objects.create_user(telephone=_tel_agent(), role=Role.AGENT)
    centre = zone.polygone.centroid
    dom = enroler_domicile(
        nom="Awa", telephone=tel, position=Point(centre.x, centre.y), precision_gps=5.0, agent=agent,
    )
    assert dom.zone_id == zone.pk
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    abo, _ = souscrire(domicile=dom)
    return abo


def test_passages_definissent_les_jours_et_recalculent_le_programme():
    zone = _zone("ZA")
    abo = _abonnement_dans(zone)
    # Zone sans tricycle : aucun jour → aucune collecte planifiée.
    assert list(zone.jours) == []
    assert abo.collectes.filter(statut=StatutCollecte.PLANIFIEE).count() == 0

    tri = _tricycle(zone.ville)
    resume = definir_passages_tricycle(tricycle=tri, affectations=[(zone, [0, 3])])

    zone.refresh_from_db()
    assert zone.jours == [0, 3]
    assert resume["abonnements_recalcules"] == 1
    planifiees = abo.collectes.filter(statut=StatutCollecte.PLANIFIEE)
    assert planifiees.count() > 0
    assert all(c.date_effective.weekday() in (0, 3) for c in planifiees)


def test_deux_tricycles_additionnent_les_jours():
    zone = _zone("ZB", x=9.75)
    t1 = _tricycle(zone.ville, code="T1")
    t2 = _tricycle(zone.ville, code="T2")
    definir_passages_tricycle(tricycle=t1, affectations=[(zone, [0])])
    definir_passages_tricycle(tricycle=t2, affectations=[(zone, [3])])
    zone.refresh_from_db()
    assert zone.jours == [0, 3]  # union des passages


def test_un_tricycle_ne_peut_pas_couvrir_deux_zones_le_meme_jour():
    za = _zone("ZC", x=9.80)
    zb = _zone("ZD", x=9.86)
    tri = _tricycle(za.ville)
    with pytest.raises(ErreurConflit):
        definir_passages_tricycle(tricycle=tri, affectations=[(za, [1]), (zb, [1])])


def test_un_tricycle_couvre_plusieurs_zones_jours_distincts():
    za = _zone("ZE", x=9.90)
    zb = _zone("ZF", x=9.96)
    tri = _tricycle(za.ville)
    definir_passages_tricycle(tricycle=tri, affectations=[(za, [0]), (zb, [3])])
    za.refresh_from_db()
    zb.refresh_from_db()
    assert za.jours == [0] and zb.jours == [3]


def test_retrait_de_tous_les_passages_vide_les_jours():
    zone = _zone("ZG", x=9.60)
    tri = _tricycle(zone.ville)
    definir_passages_tricycle(tricycle=tri, affectations=[(zone, [2])])
    zone.refresh_from_db()
    assert zone.jours == [2]
    definir_passages_tricycle(tricycle=tri, affectations=[])  # plus aucun passage
    zone.refresh_from_db()
    assert zone.jours == []


def test_modification_passages_planifie_le_push(django_capture_on_commit_callbacks):
    from unittest.mock import patch

    zone = _zone("ZH", x=9.50)
    _abonnement_dans(zone, tel="+237655000901")
    tri = _tricycle(zone.ville)
    with patch("apps.flotte.tasks.notifier_programme_modifie.delay") as delai:
        with django_capture_on_commit_callbacks(execute=True):
            definir_passages_tricycle(tricycle=tri, affectations=[(zone, [0, 3])])
    assert delai.called
