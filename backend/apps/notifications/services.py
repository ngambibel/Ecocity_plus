"""Service d'envoi multicanal (architecture §10).

`notifier(destinataire, evenement, contexte)` choisit les canaux, rend le gabarit
correspondant, envoie via le port d'intégration et trace chaque `Message`.
Par défaut : push + e-mail ; le SMS n'est utilisé que si on le demande explicitement
(réservé aux deux cas critiques du scénario).
"""

from __future__ import annotations

import logging

from apps.core.exceptions import ErreurValidation
from apps.integrations.registry import passerelle
from apps.notifications.models import (
    Canal,
    Message,
    ModeleMessage,
    NotificationInterne,
    Statut,
)

logger = logging.getLogger("ecocity.notifications")

CANAUX_PAR_DEFAUT = (Canal.PUSH, Canal.EMAIL)


class _GabaritSur(dict):
    """`format_map` qui signale toute variable manquante plutôt que de l'ignorer."""

    def __missing__(self, cle):  # noqa: D401
        raise KeyError(cle)


def _rendre(gabarit: str, contexte: dict) -> str:
    try:
        return gabarit.format_map(_GabaritSur(contexte))
    except KeyError as exc:
        raise ErreurValidation(f"Variable manquante dans le gabarit : {exc.args[0]}") from exc


def _adresse(destinataire, canal: str) -> str:
    if canal == Canal.EMAIL:
        return destinataire.email
    if canal == Canal.SMS:
        return destinataire.telephone
    if canal == Canal.PUSH:
        appareil = destinataire.appareils.filter(actif=True).first()
        return appareil.jeton_fcm if appareil else ""
    return ""


def _envoyer(canal: str, adresse: str, sujet: str, corps: str):
    porte = passerelle(canal)
    if canal == Canal.PUSH:
        return porte.envoyer(jeton_fcm=adresse, titre=sujet, corps=corps)
    if canal == Canal.EMAIL:
        return porte.envoyer(destinataire=adresse, sujet=sujet, corps=corps)
    return porte.envoyer(destinataire=adresse, texte=corps)  # SMS


def notifier(destinataire, evenement: str, contexte: dict | None = None, *, canaux=None) -> list[Message]:
    """Envoie `evenement` à `destinataire` sur les canaux retenus. Retourne les Message créés.

    Un canal sans gabarit actif ou sans adresse (e-mail vide, pas d'appareil) est ignoré
    silencieusement — on ne bloque jamais un événement métier sur une notification.
    """
    contexte = contexte or {}
    canaux = tuple(canaux) if canaux is not None else CANAUX_PAR_DEFAUT
    gabarits = {
        m.canal: m
        for m in ModeleMessage.objects.filter(evenement=evenement, canal__in=canaux, actif=True)
    }

    messages: list[Message] = []
    for canal in canaux:
        gabarit = gabarits.get(canal)
        if gabarit is None:
            continue
        adresse = _adresse(destinataire, canal)
        if not adresse:
            continue

        message = Message.objects.create(
            destinataire=destinataire,
            evenement=evenement,
            canal=canal,
            sujet=_rendre(gabarit.sujet, contexte),
            corps=_rendre(gabarit.corps, contexte),
        )
        try:
            resultat = _envoyer(canal, adresse, message.sujet, message.corps)
        except Exception as exc:  # un fournisseur qui tombe n'arrête pas le métier
            logger.exception("Envoi %s échoué", canal)
            message.statut, message.erreur = Statut.ECHEC, str(exc)
        else:
            message.identifiant_fournisseur = resultat.identifiant_externe
            message.statut = Statut.ENVOYE if resultat.accepte else Statut.ECHEC
            message.erreur = resultat.erreur
        message.tentatives += 1
        message.save(update_fields=["statut", "identifiant_fournisseur", "erreur", "tentatives", "modifie_le"])
        messages.append(message)

    return messages


def notifier_administrateurs(
    evenement: str,
    contexte: dict | None = None,
    *,
    titre: str,
    corps: str = "",
    lien: str = "",
) -> int:
    """Notifie **tous les administrateurs** d'un événement.

    Pour chaque admin : crée une **notification interne** (la cloche du back-office, toujours
    visible) puis tente le **push + e-mail** via `notifier()` (ignoré en silence si pas de
    gabarit/appareil/adresse). Renvoie le nombre d'administrateurs notifiés.

    Import local du modèle Utilisateur pour éviter un cycle d'import au chargement de l'app.
    """
    from apps.comptes.models import Role, Utilisateur

    contexte = contexte or {}
    admins = list(Utilisateur.objects.filter(role=Role.ADMINISTRATEUR, is_active=True))
    for admin in admins:
        NotificationInterne.objects.create(
            destinataire=admin, evenement=evenement, titre=titre, corps=corps, lien=lien
        )
        # Push + e-mail : réel une fois les gabarits/appareils en place, simulé en dev.
        notifier(admin, evenement, contexte)
    return len(admins)
