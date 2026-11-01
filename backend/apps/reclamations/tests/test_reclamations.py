"""Tests des réclamations : fenêtre 24h, décision 48h, avoir au prorata, endpoint client."""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.abonnements.models import Avoir
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurConflit
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.reclamations.models import Reclamation, StatutReclamation
from apps.reclamations.services import creer_reclamation, decider_reclamation
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


@pytest.fixture
def collectes():
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone="+237655000111", position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    _abo, cs = souscrire(domicile=dom, duree_mois=1, date_paiement=aujourdhui())
    return dom, sorted((c for c in cs if c.statut == StatutCollecte.PLANIFIEE), key=lambda c: c.date_effective)


def test_contestation_hors_delai_refusee(collectes):
    _dom, cs = collectes
    c = cs[0]
    c.date_effective = aujourdhui() - dt.timedelta(days=5)
    c.save(update_fields=["date_effective"])
    with pytest.raises(ErreurConflit):
        creer_reclamation(collecte=c, par=None, motif="pas passé")


def test_acceptation_cree_un_avoir_au_prorata(collectes):
    _dom, cs = collectes
    # 3 collectes réelles -> valeur d'une collecte = 3000 / 3 = 1000.
    for c in cs[:2]:
        c.statut = StatutCollecte.EFFECTUEE
        c.save(update_fields=["statut"])
    cs[2].statut = StatutCollecte.MANQUEE
    cs[2].save(update_fields=["statut"])

    r = creer_reclamation(collecte=cs[0], par=None, motif="poubelle non prise")
    assert r.statut == StatutReclamation.OUVERTE

    decider_reclamation(r, accepter=True, par=None)
    r.refresh_from_db()
    assert r.statut == StatutReclamation.ACCEPTEE
    assert r.montant_avoir == 1000
    assert Avoir.objects.filter(client=r.client, montant=1000).exists()


def test_rejet_sans_avoir_puis_rejoue_refuse(collectes):
    _dom, cs = collectes
    r = creer_reclamation(collecte=cs[0], par=None, motif="test")
    decider_reclamation(r, accepter=False, par=None, commentaire="collecte bien effectuée")
    r.refresh_from_db()
    assert r.statut == StatutReclamation.REJETEE
    assert Avoir.objects.count() == 0
    with pytest.raises(ErreurConflit):
        decider_reclamation(r, accepter=True, par=None)


def test_endpoint_client_ouvre_une_reclamation(collectes):
    dom, cs = collectes
    user = Utilisateur.objects.create_user(telephone="+237655000111", role=Role.CLIENT, password="x")
    api = APIClient()
    api.force_authenticate(user=user)

    r = api.post("/api/v1/moi/reclamations/", {"collecte_id": str(cs[0].pk), "motif": "non collecté"}, format="json")
    assert r.status_code == 201
    assert Reclamation.objects.filter(collecte=cs[0]).exists()

    # Collecte d'un autre compte : refusée.
    autre = Utilisateur.objects.create_user(telephone="+237655000222", role=Role.CLIENT, password="x")
    api2 = APIClient()
    api2.force_authenticate(user=autre)
    r2 = api2.post("/api/v1/moi/reclamations/", {"collecte_id": str(cs[1].pk), "motif": "x"}, format="json")
    assert r2.status_code == 404
