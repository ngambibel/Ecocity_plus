"""Sélection des passerelles par configuration (§9).

`settings.INTEGRATIONS` associe un nom logique au chemin de la classe d'adaptateur.
En dev/test : simulateurs. En prod (Étape 7+) : CamPay, Anymail, FCM, etc.
Le métier appelle `passerelle("paiement")` sans connaître l'implémentation.
"""

from __future__ import annotations

from functools import cache

from django.conf import settings
from django.utils.module_loading import import_string

NOMS_CONNUS = frozenset({"paiement", "sms", "code", "email", "push", "itineraire"})


@cache
def passerelle(nom: str):
    """Instancie (et met en cache) la passerelle configurée pour `nom`."""
    if nom not in NOMS_CONNUS:
        raise ValueError(f"Passerelle inconnue : {nom!r}. Attendu l'un de {sorted(NOMS_CONNUS)}.")
    config = getattr(settings, "INTEGRATIONS", {})
    try:
        chemin = config[nom]
    except KeyError as exc:
        raise ValueError(f"settings.INTEGRATIONS ne définit pas {nom!r}.") from exc
    return import_string(chemin)()


def reinitialiser_cache() -> None:
    """Vide le cache (tests qui basculent d'adaptateur)."""
    passerelle.cache_clear()
