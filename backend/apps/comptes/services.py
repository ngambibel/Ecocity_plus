"""Services métier des comptes (jamais de règle métier dans les vues)."""

from django.db import transaction

from apps.comptes.models import Appareil, Plateforme, Utilisateur
from apps.core.dates import maintenant


@transaction.atomic
def enregistrer_appareil(
    utilisateur: Utilisateur,
    *,
    identifiant_appareil: str,
    plateforme: str,
    jeton_fcm: str = "",
) -> Appareil:
    """Enregistre/active l'appareil courant et **désactive les autres** de l'utilisateur.

    Garantit la règle « un appareil actif par collecteur » : la connexion depuis un
    nouveau téléphone bascule l'appareil actif, sans jamais en laisser deux.
    """
    if plateforme not in Plateforme.values:
        raise ValueError(f"Plateforme inconnue : {plateforme!r}")

    # On désactive d'abord les autres pour ne pas heurter la contrainte d'unicité partielle.
    Appareil.objects.filter(utilisateur=utilisateur, actif=True).exclude(
        identifiant_appareil=identifiant_appareil
    ).update(actif=False)

    appareil, _ = Appareil.objects.update_or_create(
        utilisateur=utilisateur,
        identifiant_appareil=identifiant_appareil,
        defaults={
            "plateforme": plateforme,
            "jeton_fcm": jeton_fcm,
            "actif": True,
            "derniere_connexion": maintenant(),
        },
    )
    return appareil
