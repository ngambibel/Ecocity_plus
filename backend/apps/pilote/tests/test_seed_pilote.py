"""Test de la commande seed_pilote : peuple une zone pilote collectée sur 4 semaines."""

import datetime as dt

import pytest
from django.core.management import call_command

from apps.clients.models import Domicile
from apps.core.dates import aujourdhui
from apps.paiements.models import Paiement, StatutPaiement
from apps.pilote.services import indicateurs_pilote
from apps.zones.models import Zone

pytestmark = pytest.mark.django_db


def test_seed_pilote_peuple_zone_collectee():
    call_command("seed_pilote", domiciles=6)

    zone = Zone.objects.get(code="ZP")
    assert Domicile.objects.filter(zone=zone).count() == 6
    # Un paiement espèces confirmé par domicile.
    assert Paiement.objects.filter(statut=StatutPaiement.CONFIRME).count() == 6

    ind = indicateurs_pilote(
        debut=aujourdhui() - dt.timedelta(days=28), fin=aujourdhui(), zone=zone
    )
    assert ind["effectuees"] > 0  # des collectes ont été réalisées
    assert ind["taux_realisation"] is not None
    assert ind["km_total"] > 0
    assert ind["voyages_decharge"] > 0


def test_seed_pilote_ne_rejoue_pas(capfd):
    call_command("seed_pilote", domiciles=4)
    avant = Domicile.objects.filter(zone__code="ZP").count()
    call_command("seed_pilote", domiciles=4)  # 2e appel : no-op
    assert Domicile.objects.filter(zone__code="ZP").count() == avant
