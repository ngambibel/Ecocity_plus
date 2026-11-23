"""Représentations pour l'API du compte client (app Client, §7)."""

from __future__ import annotations

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.core.dates import aujourdhui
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


def _abonnement_courant(domicile):
    """Abonnement actif couvrant aujourd'hui, sinon le prochain à venir (non encore expiré)."""
    auj = aujourdhui()
    actifs = [
        a for a in Abonnement.objects.filter(domicile=domicile, statut=StatutAbonnement.ACTIF)
        if a.fin > auj
    ]
    if not actifs:
        return None
    couvrants = [a for a in actifs if a.debut <= auj < a.fin]
    return couvrants[0] if couvrants else min(actifs, key=lambda a: a.debut)


def _qr_jeton(domicile) -> str | None:
    """Jeton du QR attribué du domicile (lecture seule, sans en créer). None si aucun."""
    from apps.clients.models import StatutQr

    qr = domicile.qr_codes.filter(statut=StatutQr.ATTRIBUE).order_by("-attribue_le").first()
    return qr.jeton if qr else None


def domicile_resume(domicile) -> dict:
    """Carte « mes domiciles » : statut, fin d'abonnement courant, montants, et jeton QR."""
    abo = _abonnement_courant(domicile)
    return {
        "domicile_id": str(domicile.pk),
        "repere": domicile.repere,
        "zone": domicile.zone.code if domicile.zone_id else "",
        "statut": domicile.statut,
        "abonnement_fin": abo.fin.isoformat() if abo else None,
        "montants": montants_renouvellement(domicile),
        # Jeton du QR (affichage hors-ligne côté client). None tant que l'agent n'a pas posé le QR.
        "qr_jeton": _qr_jeton(domicile),
    }


def collecte_resume(collecte) -> dict:
    return {
        "date": collecte.date_effective.isoformat(),
        "statut": collecte.statut,
        "type": collecte.type,
    }


def paiement_resume(paiement) -> dict:
    """Historique de paiement côté client (montant visible : c'est son argent)."""
    return {
        "reference": paiement.reference_interne or paiement.recu,
        "montant": paiement.montant,
        "moyen": paiement.moyen,
        "operateur": paiement.operateur,
        "statut": paiement.statut,
        "duree_mois": paiement.duree_mois,
        "date": paiement.cree_le.isoformat(),
    }
