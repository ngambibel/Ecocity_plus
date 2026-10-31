"""Tests webhook + réconciliation : crédit exactement une fois, écart, succès tardif."""

import datetime as dt
import json

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.abonnements.models import Abonnement
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.integrations.simulateurs import SimulateurPaiement
from apps.paiements.models import EvenementWebhook, Operateur, Paiement, StatutPaiement
from apps.paiements.services import (
    initier_paiement_mobile,
    reconcilier_en_attente,
    traiter_evenement,
)
from apps.tarification.services import proposer_tarif
from apps.zones.models import Zone
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db


def _domicile(tel="+237655000111"):
    if not Zone.objects.filter(code="Z1").exists():
        poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
        creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone=f"+23761{tel[-7:]}", role=Role.AGENT)
    dom = enroler_domicile(nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=dom, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    return dom


def _initier():
    dom = _domicile()
    paiement, _ = initier_paiement_mobile(
        domicile=dom, duree_mois=1, payeur="+237690000000", operateur=Operateur.MTN
    )
    return dom, paiement


def _payload(paiement, statut="SUCCESSFUL"):
    return {
        "reference": paiement.reference,          # réf fournisseur (SIM-...)
        "external_reference": paiement.reference_interne,  # notre réf
        "status": statut,
    }


@override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
def test_webhook_rejoue_trois_fois_credite_une_seule_fois(client):
    dom, paiement = _initier()
    SimulateurPaiement.confirmer(paiement.reference, montant=paiement.montant)
    url = reverse("webhook-campay")
    corps = json.dumps(_payload(paiement))

    for _ in range(3):  # webhook rejoué 3×
        r = client.post(url, data=corps, content_type="application/json")
        assert r.status_code == 200

    assert EvenementWebhook.objects.count() == 1          # un seul événement (unicité)
    assert Abonnement.objects.filter(domicile=dom).count() == 1  # exactement un abonnement
    paiement.refresh_from_db()
    assert paiement.statut == StatutPaiement.CONFIRME


def test_reconciliation_credite_un_paiement_devenu_reussi():
    dom, paiement = _initier()
    SimulateurPaiement.confirmer(paiement.reference, montant=paiement.montant)
    compteur = reconcilier_en_attente()
    assert compteur["credite"] == 1
    paiement.refresh_from_db()
    assert paiement.statut == StatutPaiement.CONFIRME
    assert Abonnement.objects.filter(domicile=dom).count() == 1


def test_reconciliation_echoue_apres_quinze_minutes_sans_paiement():
    _dom, paiement = _initier()  # simulateur reste « en attente »
    vieux = timezone.now() - dt.timedelta(minutes=20)
    Paiement.objects.filter(pk=paiement.pk).update(cree_le=vieux)
    reconcilier_en_attente(limite_echec_minutes=15)
    paiement.refresh_from_db()
    assert paiement.statut == StatutPaiement.ECHOUE


def test_succes_tardif_apres_echec_est_credite():
    dom, paiement = _initier()
    Paiement.objects.filter(pk=paiement.pk).update(
        statut=StatutPaiement.ECHOUE, cree_le=timezone.now() - dt.timedelta(minutes=20)
    )
    SimulateurPaiement.confirmer(paiement.reference, montant=paiement.montant)  # paiement arrive tard
    reconcilier_en_attente()
    paiement.refresh_from_db()
    assert paiement.statut == StatutPaiement.CONFIRME
    assert Abonnement.objects.filter(domicile=dom).count() == 1


def test_ecart_de_montant_signale_sans_crediter():
    dom, paiement = _initier()
    # L'opérateur confirme un montant différent de l'attendu.
    SimulateurPaiement.confirmer(paiement.reference, montant=paiement.montant - 500)
    evenement = EvenementWebhook.objects.create(
        fournisseur="campay", identifiant=paiement.reference,
        payload=_payload(paiement), reference=paiement.reference_interne,
    )
    resultat = traiter_evenement(evenement)
    assert resultat == "ecart_montant"
    paiement.refresh_from_db()
    assert paiement.statut == StatutPaiement.EN_ATTENTE
    assert Abonnement.objects.filter(domicile=dom).count() == 0
