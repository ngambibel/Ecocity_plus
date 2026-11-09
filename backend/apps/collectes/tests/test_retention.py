"""Tests de la purge des photos de preuve après rétention (§9)."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.clients.services import enroler_domicile
from apps.collectes.models import MethodePassage, Passage, StatutPassage
from apps.collectes.retention import purger_photos
from apps.comptes.models import Role, Utilisateur
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db
POS = Point(9.705, 4.055)


@pytest.fixture
def collecte_collecteur():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    collecteur = Utilisateur.objects.create_user(telephone="+237600000010", role=Role.COLLECTEUR)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=POS, precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    collecte = next(c for c in collectes if c.statut == StatutCollecte.PLANIFIEE)
    return collecte, collecteur


def _passage_avec_photo(collecte, collecteur, *, identifiant, cle):
    p = Passage.objects.create(
        collecte=collecte, identifiant_appareil=identifiant, horodatage_appareil=timezone.now(),
        position=POS, methode=MethodePassage.PHOTO, statut=StatutPassage.CLIENT_ABSENT,
        photo=cle, collecteur=collecteur,
    )
    return p


def _vieillir(passage, jours):
    vieux = timezone.now() - dt.timedelta(days=jours)
    Passage.objects.filter(pk=passage.pk).update(cree_le=vieux)


def test_purge_supprime_la_photo_ancienne_et_garde_la_recente(collecte_collecteur):
    collecte, collecteur = collecte_collecteur
    cle_vieille = default_storage.save("preuve-vieille.jpg", ContentFile(b"vieille"))
    cle_recente = default_storage.save("preuve-recente.jpg", ContentFile(b"recente"))
    vieux = _passage_avec_photo(collecte, collecteur, identifiant="dev-old", cle=cle_vieille)
    recent = _passage_avec_photo(collecte, collecteur, identifiant="dev-new", cle=cle_recente)
    _vieillir(vieux, 400)  # > 12 mois

    try:
        rapport = purger_photos()

        assert rapport["passages"] == 1 and rapport["objets_supprimes"] == 1
        vieux.refresh_from_db()
        recent.refresh_from_db()
        assert vieux.photo == "" and not default_storage.exists(cle_vieille)
        assert recent.photo == cle_recente and default_storage.exists(cle_recente)
    finally:
        for cle in (cle_vieille, cle_recente):
            if default_storage.exists(cle):
                default_storage.delete(cle)


def test_purge_dry_run_ne_supprime_rien(collecte_collecteur):
    collecte, collecteur = collecte_collecteur
    cle = default_storage.save("preuve-dry.jpg", ContentFile(b"x"))
    vieux = _passage_avec_photo(collecte, collecteur, identifiant="dev-dry", cle=cle)
    _vieillir(vieux, 400)

    try:
        rapport = purger_photos(dry_run=True)
        assert rapport["passages"] == 1 and rapport["objets_supprimes"] == 0
        vieux.refresh_from_db()
        assert vieux.photo == cle and default_storage.exists(cle)  # intact
    finally:
        if default_storage.exists(cle):
            default_storage.delete(cle)


def test_purge_idempotente(collecte_collecteur):
    collecte, collecteur = collecte_collecteur
    cle = default_storage.save("preuve-idem.jpg", ContentFile(b"x"))
    vieux = _passage_avec_photo(collecte, collecteur, identifiant="dev-idem", cle=cle)
    _vieillir(vieux, 400)

    purger_photos()
    rapport = purger_photos()  # 2ᵉ passage : plus rien à purger
    assert rapport["passages"] == 0 and rapport["objets_supprimes"] == 0


def test_purge_avant_explicite(collecte_collecteur):
    collecte, collecteur = collecte_collecteur
    cle = default_storage.save("preuve-avant.jpg", ContentFile(b"x"))
    p = _passage_avec_photo(collecte, collecteur, identifiant="dev-avant", cle=cle)
    _vieillir(p, 40)  # ~40 jours : sous le seuil par défaut (12 mois)

    try:
        assert purger_photos()["passages"] == 0  # trop récent pour la rétention par défaut
        # Mais avec un seuil à il y a 10 jours, le passage de 40 jours est purgé.
        seuil = timezone.now() - dt.timedelta(days=10)
        assert purger_photos(seuil)["passages"] == 1
    finally:
        if default_storage.exists(cle):
            default_storage.delete(cle)
