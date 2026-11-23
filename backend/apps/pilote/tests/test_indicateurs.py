"""Tests des indicateurs du pilote : taux de réalisation, N foyers/jour, km, photo, semaines."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.clients.services import enroler_domicile
from apps.collectes.models import (
    MethodePassage,
    Passage,
    PriseService,
    StatutPassage,
    VidageDecharge,
)
from apps.comptes.models import Role, Utilisateur
from apps.pilote.services import indicateurs_pilote, par_semaine
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.models import Zone
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

POS = Point(9.705, 4.055)


@pytest.fixture
def scenario():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    zone = creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    collecteur = Utilisateur.objects.create_user(telephone="+237600000010", role=Role.COLLECTEUR)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=POS, precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))

    planifiees = sorted(
        (c for c in collectes if c.statut == StatutCollecte.PLANIFIEE),
        key=lambda c: c.date_effective,
    )
    eff1, eff2, man = planifiees[0], planifiees[1], planifiees[2]
    for c in (eff1, eff2):
        c.statut = StatutCollecte.EFFECTUEE
        c.save(update_fields=["statut"])
    man.statut = StatutCollecte.MANQUEE
    man.save(update_fields=["statut"])

    # Prise de service (km) + vidage sur la tournée du 1er arrêt effectué.
    PriseService.objects.create(
        tournee=eff1.tournee, collecteur=collecteur, km_depart=1000, km_arrivee=1040
    )
    VidageDecharge.objects.create(tournee=eff1.tournee, heure=dt.datetime(2026, 1, 6, 10, 0, tzinfo=dt.UTC))

    # Deux validations collectées : une par QR, une par photo (suspecte).
    def _passage(collecte, ident, methode, suspect):
        return Passage.objects.create(
            collecte=collecte, identifiant_appareil=ident, horodatage_appareil=dt.datetime(2026, 1, 6, 8, tzinfo=dt.UTC),
            position=POS, methode=methode, statut=StatutPassage.COLLECTE, collecteur=collecteur, suspect=suspect,
        )

    _passage(eff1, "p-qr", MethodePassage.QR, False)
    _passage(eff2, "p-photo", MethodePassage.PHOTO, True)

    return {"zone": zone, "debut": eff1.date_effective, "fin": man.date_effective}


def test_indicateurs_globaux(scenario):
    ind = indicateurs_pilote(debut=scenario["debut"], fin=scenario["fin"])
    assert ind["effectuees"] == 2
    assert ind["manquees"] == 1
    assert ind["dus"] == 3
    assert ind["taux_realisation"] == round(100 * 2 / 3, 1)  # 66.7
    assert ind["foyers"] == 1
    assert ind["jours_collecte"] == 2  # deux dates distinctes
    assert ind["n_foyers_par_jour"] == 0.5
    assert ind["km_total"] == 40
    assert ind["voyages_decharge"] == 1
    assert ind["validations"] == 2
    assert ind["validations_photo"] == 1
    assert ind["part_photo"] == 50.0
    assert ind["passages_suspects"] == 1


def test_filtre_par_zone(scenario):
    from apps.zones.services import ville_par_defaut

    autre = Zone.objects.create(
        code="Z9", nom="Vide",
        polygone=MultiPolygon(Polygon([(1, 1), (1, 2), (2, 2), (2, 1), (1, 1)])),
        jours=[0], prix_plancher=3000, ville=ville_par_defaut(),
    )
    ind = indicateurs_pilote(debut=scenario["debut"], fin=scenario["fin"], zone=autre)
    assert ind["effectuees"] == 0 and ind["validations"] == 0
    # La zone du scénario garde ses mesures.
    ind_z1 = indicateurs_pilote(debut=scenario["debut"], fin=scenario["fin"], zone=scenario["zone"])
    assert ind_z1["effectuees"] == 2


def test_decoupage_par_semaine(scenario):
    semaines = par_semaine(debut=scenario["debut"], fin=scenario["fin"])
    assert len(semaines) >= 1
    assert sum(s["effectuees"] for s in semaines) == 2
    assert all("label" in s for s in semaines)
