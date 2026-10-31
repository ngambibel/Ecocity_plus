"""Représentations pour l'API du compte client (app Client, §7)."""

from __future__ import annotations

from apps.core.exceptions import ErreurValidation
from apps.paiements.services import montant_du

#: Durées d'abonnement proposées au renouvellement.
DUREES = (1, 3, 6)


def montants_renouvellement(domicile) -> dict[str, int]:
    """Montant dû (serveur) par durée proposée ; vide si aucun tarif validé."""
    montants: dict[str, int] = {}
    for duree in DUREES:
        try:
            montants[str(duree)] = montant_du(domicile, duree)
        except ErreurValidation:
            return {}
    return montants


def domicile_pour_renouvellement(domicile) -> dict:
    """Infos d'un domicile + montants, pour l'écran « Renouveler »."""
    return {
        "domicile_id": str(domicile.pk),
        "repere": domicile.repere,
        "zone": domicile.zone.code if domicile.zone_id else "",
        "statut": domicile.statut,
        "montants": montants_renouvellement(domicile),
    }
