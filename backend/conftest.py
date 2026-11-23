"""Configuration pytest : rend le paquet `config` et `apps` importable."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

#: Simulateurs d'intégration (jamais de vrai fournisseur en test), quelle que soit la
#: configuration `.env` locale (ex. FCM/CamPay réels activés pour le dev manuel).
_SIMULATEURS = {
    "paiement": "apps.integrations.simulateurs.SimulateurPaiement",
    "sms": "apps.integrations.simulateurs.SimulateurSMS",
    "code": "apps.integrations.simulateurs.SimulateurCode",
    "email": "apps.integrations.simulateurs.SimulateurEmail",
    "push": "apps.integrations.simulateurs.SimulateurPush",
    "itineraire": "apps.integrations.itineraire.ItineraireDeuxOpt",
}


@pytest.fixture(autouse=True)
def _integrations_simulees(settings):
    """Force les simulateurs et vide le cache du registre avant/après chaque test."""
    from apps.integrations import registry

    settings.INTEGRATIONS = {**settings.INTEGRATIONS, **_SIMULATEURS}
    registry.reinitialiser_cache()
    yield
    registry.reinitialiser_cache()
