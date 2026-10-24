"""Tests des règles terrain : géorepérage, horodatage, idempotence, incidents, clôture."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.clients.services import attribuer_qr, desactiver_qr, enroler_domicile
from apps.collectes.models import (
    DecisionAbsenceCollecte,
    MethodePassage,
    Passage,
    StatutPassage,
)
from apps.collectes.services import (
    cloturer_service,
    decider_absence,
    declarer_incident,
    ordonner_tournee,
    prendre_service,
    valider_par_qr,
    valider_passage,
)
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import FUSEAU_DOUALA
from apps.core.exceptions import ErreurValidation
from apps.planification.models import CollectePlanifiee, StatutCollecte, TypeCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

POS = Point(9.705, 4.055)          # position du domicile
PROCHE = Point(9.7052, 4.055)      # ~22 m -> dans le géorepérage
LOIN = Point(9.705, 4.056)         # ~111 m -> hors géorepérage


def _horodatage(jour: dt.date) -> dt.datetime:
    return dt.datetime(jour.year, jour.month, jour.day, 8, 0, tzinfo=FUSEAU_DOUALA)


@pytest.fixture
def contexte():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    collecteur = Utilisateur.objects.create_user(telephone="+237600000010", role=Role.COLLECTEUR)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=POS, precision_gps=5.0)
    qr = attribuer_qr(dom)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    collecte = next(c for c in collectes if c.statut == StatutCollecte.PLANIFIEE)
    return {"dom": dom, "qr": qr, "collecteur": collecteur, "collecte": collecte}


def test_validation_dans_le_georeperage(contexte):
    c = contexte["collecte"]
    p = valider_passage(
        c, collecteur=contexte["collecteur"], identifiant="dev-1",
        horodatage_appareil=_horodatage(c.date_effective), position=PROCHE, methode=MethodePassage.QR,
    )
    c.refresh_from_db()
    assert p.statut == StatutPassage.COLLECTE and c.statut == StatutCollecte.EFFECTUEE
    assert p.distance_domicile < 50


def test_georeperage_refuse_trop_loin(contexte):
    c = contexte["collecte"]
    with pytest.raises(ErreurValidation):
        valider_passage(c, collecteur=contexte["collecteur"], identifiant="dev-2",
                        horodatage_appareil=_horodatage(c.date_effective), position=LOIN)


def test_horodatage_hors_jour_refuse(contexte):
    c = contexte["collecte"]
    with pytest.raises(ErreurValidation):
        valider_passage(c, collecteur=contexte["collecteur"], identifiant="dev-3",
                        horodatage_appareil=_horodatage(c.date_effective + dt.timedelta(days=1)), position=PROCHE)


def test_idempotence_synchro(contexte):
    c = contexte["collecte"]
    kw = dict(collecteur=contexte["collecteur"], identifiant="dev-same",
              horodatage_appareil=_horodatage(c.date_effective), position=PROCHE)
    p1 = valider_passage(c, **kw)
    p2 = valider_passage(c, **kw)  # synchro rejouée
    assert p1.pk == p2.pk
    assert Passage.objects.filter(identifiant_appareil="dev-same").count() == 1


def test_validation_par_qr(contexte):
    c = contexte["collecte"]
    p = valider_par_qr(
        contexte["qr"].jeton, collecteur=contexte["collecteur"], identifiant="dev-qr",
        horodatage_appareil=_horodatage(c.date_effective), position=PROCHE,
    )
    assert p.collecte == c and p.methode == MethodePassage.QR


def test_qr_desactive_refuse(contexte):
    desactiver_qr(contexte["qr"])
    c = contexte["collecte"]
    with pytest.raises(ErreurValidation):
        valider_par_qr(contexte["qr"].jeton, collecteur=contexte["collecteur"], identifiant="dev-qr2",
                       horodatage_appareil=_horodatage(c.date_effective), position=PROCHE)


def test_validation_photo_est_suspecte(contexte):
    c = contexte["collecte"]
    p = valider_passage(c, collecteur=contexte["collecteur"], identifiant="dev-photo",
                        horodatage_appareil=_horodatage(c.date_effective), position=PROCHE,
                        methode=MethodePassage.PHOTO, photo="cle/photo.jpg")
    assert p.suspect is True


def test_photo_obligatoire_en_methode_photo(contexte):
    c = contexte["collecte"]
    with pytest.raises(ErreurValidation):
        valider_passage(c, collecteur=contexte["collecteur"], identifiant="dev-nophoto",
                        horodatage_appareil=_horodatage(c.date_effective), position=PROCHE,
                        methode=MethodePassage.PHOTO)


def test_incident_client_absent_ouvre_une_decision(contexte):
    c = contexte["collecte"]
    passage, decision = declarer_incident(
        c, collecteur=contexte["collecteur"], identifiant="dev-inc",
        horodatage_appareil=_horodatage(c.date_effective), position=PROCHE,
        statut=StatutPassage.CLIENT_ABSENT, photo="cle/inc.jpg",
    )
    assert decision is not None and passage.statut == StatutPassage.CLIENT_ABSENT


def test_incident_sans_photo_refuse(contexte):
    c = contexte["collecte"]
    with pytest.raises(ErreurValidation):
        declarer_incident(c, collecteur=contexte["collecteur"], identifiant="dev-inc2",
                          horodatage_appareil=_horodatage(c.date_effective), position=PROCHE,
                          statut=StatutPassage.REFUS, photo="")


def test_decision_rattrapage_cree_une_collecte(contexte):
    c = contexte["collecte"]
    _p, decision = declarer_incident(
        c, collecteur=contexte["collecteur"], identifiant="dev-inc3",
        horodatage_appareil=_horodatage(c.date_effective), position=PROCHE,
        statut=StatutPassage.CLIENT_ABSENT, photo="cle/inc.jpg",
    )
    superviseur = Utilisateur.objects.create_user(telephone="+237600000011", role=Role.SUPERVISEUR)
    decider_absence(decision, choix=DecisionAbsenceCollecte.RATTRAPAGE, par=superviseur)
    c.refresh_from_db()
    assert c.statut == StatutCollecte.MANQUEE
    assert CollectePlanifiee.objects.filter(abonnement=c.abonnement, type=TypeCollecte.RATTRAPAGE).exists()


def test_prise_de_service_bloquee_si_checklist_rouge(contexte):
    c = contexte["collecte"]
    with pytest.raises(ErreurValidation):
        prendre_service(tournee=c.tournee, collecteur=contexte["collecteur"], km_depart=1000,
                        checklist={"pneus": True, "freins": False, "bache": True})


def test_cloture_marque_les_non_visites_manques(contexte):
    c = contexte["collecte"]
    prise = prendre_service(tournee=c.tournee, collecteur=contexte["collecteur"], km_depart=1000,
                            checklist={"pneus": True, "freins": True, "bache": True})
    n = cloturer_service(prise, km_arrivee=1040)
    c.refresh_from_db()
    assert n >= 1 and c.statut == StatutCollecte.MANQUEE


def test_ordonner_tournee_affecte_un_ordre(contexte):
    c = contexte["collecte"]
    ordres = ordonner_tournee(c.tournee, depot=Point(9.700, 4.050))
    assert ordres and ordres[0].ordre == 1
