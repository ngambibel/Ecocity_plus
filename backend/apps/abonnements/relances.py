"""Relances d'abonnement (§7.4) : rappels J-5 / J-2 / J0 et avis de suspension.

Chaque relance est **unique par (abonnement, type)** : la tâche quotidienne (8 h) peut être
rejouée sans doublon. L'envoi passe par les ports (`notifier` push+e-mail ; SMS pour la
suspension) — best-effort : un envoi raté (gabarit absent, adresse manquante) n'empêche
jamais d'enregistrer la relance.
"""

from __future__ import annotations

import datetime as dt

from apps.abonnements.models import Abonnement, Relance, StatutAbonnement, TypeRelance
from apps.core.dates import aujourdhui

#: Jours avant expiration déclenchant un rappel → type de relance.
#: **Rappel chaque jour pendant les 7 derniers jours** (J-7 … J-1), puis le jour J (J0).
#: La tâche quotidienne envoie au plus un rappel par jour et par abonnement (unicité par type).
_RAPPELS = {
    7: TypeRelance.J7,
    6: TypeRelance.J6,
    5: TypeRelance.J5,
    4: TypeRelance.J4,
    3: TypeRelance.J3,
    2: TypeRelance.J2,
    1: TypeRelance.J1,
    0: TypeRelance.J0,
}
#: Durée de grâce après expiration avant l'avis de suspension (scénario : 3 jours).
GRACE_JOURS = 3


def _destinataire(client):
    """Compte utilisateur (rôle client) correspondant au téléphone du client, ou None."""
    from apps.comptes.models import Role, Utilisateur

    return Utilisateur.objects.filter(telephone=client.telephone, role=Role.CLIENT, telephone_verifie=True).first()


def _contexte(abonnement) -> dict:
    return {
        "client": abonnement.client.nom,
        "domicile": abonnement.domicile.repere or "",
        "fin": abonnement.fin.isoformat(),
    }


def _envoyer(abonnement, type_: str) -> None:
    """Envoi best-effort d'une relance (push+e-mail ; SMS en plus pour la suspension)."""
    from apps.integrations import registry
    from apps.notifications.services import notifier

    destinataire = _destinataire(abonnement.client)
    evenement = f"relance_{type_}"
    if destinataire is not None:
        try:
            notifier(destinataire, evenement, _contexte(abonnement))
        except Exception:  # noqa: BLE001 — l'échec d'envoi ne doit pas bloquer la relance
            pass
    if type_ == TypeRelance.SUSPENSION and abonnement.client.telephone:
        try:
            registry.passerelle("sms").envoyer(
                destinataire=abonnement.client.telephone,
                texte=f"EcoCity : abonnement suspendu (domicile {abonnement.domicile.repere}). "
                      f"Renouvelez pour reprendre la collecte.",
            )
        except Exception:  # noqa: BLE001
            pass


def _relancer(abonnement, type_: str) -> bool:
    """Crée la relance si absente et l'envoie. Renvoie True si nouvellement envoyée."""
    _relance, cree = Relance.objects.get_or_create(abonnement=abonnement, type=type_)
    if cree:
        _envoyer(abonnement, type_)
    return cree


def traiter_relances(*, aujourd: dt.date | None = None, grace_jours: int = GRACE_JOURS) -> dict:
    """Envoie les relances dues ce jour. Idempotent (unicité par abonnement+type).

    - Rappels **J-5 / J-2 / J0** avant l'expiration (`abonnement.fin`).
    - **Avis de suspension** quand la grâce est épuisée (`fin + grace == aujourd`) et qu'aucun
      abonnement actif ne couvre encore le domicile.
    """
    auj = aujourd or aujourdhui()
    compteur = {t.value: 0 for t in TypeRelance}

    for abonnement in Abonnement.objects.filter(
        statut=StatutAbonnement.ACTIF
    ).select_related("client", "domicile"):
        jours_restants = (abonnement.fin - auj).days

        type_rappel = _RAPPELS.get(jours_restants)
        if type_rappel and _relancer(abonnement, type_rappel):
            compteur[type_rappel] += 1

        # Avis de suspension : la grâce vient de s'épuiser et rien ne couvre le domicile.
        if jours_restants == -grace_jours and not _domicile_couvert(abonnement.domicile, auj):
            if _relancer(abonnement, TypeRelance.SUSPENSION):
                compteur[TypeRelance.SUSPENSION] += 1

    return compteur


def _domicile_couvert(domicile, le: dt.date) -> bool:
    """Un abonnement actif couvre-t-il le domicile à la date `le` ?"""
    return any(
        a.debut <= le < a.fin
        for a in Abonnement.objects.filter(domicile=domicile, statut=StatutAbonnement.ACTIF)
    )
