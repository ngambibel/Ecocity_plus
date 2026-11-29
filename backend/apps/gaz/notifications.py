"""Notifications métier de la livraison de gaz.

Quand une commande **entre dans la file de livraison** (statut « à livrer »), on prévient
le personnel de la **ville du client** : le ou les **gérants** (superviseurs), les **agents**
et les **livreurs**. Deux canaux complémentaires :

- **push + e-mail** via `notifier()` (best-effort : ignoré si pas de gabarit/appareil/adresse) ;
- **notification interne** (la « cloche » du back-office) pour les gérants, toujours visible.

Best-effort de bout en bout : un envoi raté n'empêche jamais la commande d'avancer. Cloisonné
par ville (un gérant d'une autre ville n'est jamais notifié). Événement logique : `commande_gaz`.
"""

from __future__ import annotations

import logging

logger = logging.getLogger("ecocity.gaz")

#: Rôles prévenus d'une nouvelle commande, dans la ville du client.
EVENEMENT = "commande_gaz"


def _destinataires(ville):
    from apps.comptes.models import Role, Utilisateur

    return Utilisateur.objects.filter(
        role__in=(Role.SUPERVISEUR, Role.AGENT, Role.LIVREUR),
        is_active=True,
        ville=ville,
    )


def _contexte(commande) -> dict:
    return {
        "client": commande.client.nom,
        "format": commande.get_format_display(),
        "quantite": commande.quantite,
        "montant": commande.montant,
        "reglement": commande.get_reglement_display(),
        "repere": commande.domicile.repere or "",
        "ville": commande.client.ville.nom if commande.client.ville_id else "",
    }


def notifier_nouvelle_commande(commande) -> int:
    """Prévient le personnel de la ville du client d'une commande prête à livrer.

    Renvoie le nombre de destinataires traités. Sans ville sur le client (donnée incomplète),
    on ne notifie personne plutôt que tout le monde (cf. règle de cloisonnement par ville).
    """
    from apps.comptes.models import Role
    from apps.notifications.models import NotificationInterne
    from apps.notifications.services import notifier

    ville = commande.client.ville
    if ville is None:
        return 0

    contexte = _contexte(commande)
    titre = f"Nouvelle commande de gaz — {commande.client.nom}"
    corps = (
        f"{commande.quantite} × {commande.get_format_display()} "
        f"({commande.montant} FCFA, {commande.get_reglement_display()})"
    )
    lien = "/gestion/gaz/commandes/"

    traites = 0
    for destinataire in _destinataires(ville):
        # Cloche back-office : réservée aux rôles qui ouvrent le back-office (gérants).
        if destinataire.role == Role.SUPERVISEUR:
            NotificationInterne.objects.create(
                destinataire=destinataire, evenement=EVENEMENT,
                titre=titre, corps=corps, lien=lien,
            )
        try:
            notifier(destinataire, EVENEMENT, contexte)
        except Exception:  # noqa: BLE001 — une notification ne bloque jamais la commande
            logger.exception("Notification de commande gaz échouée pour %s", destinataire.pk)
        traites += 1
    return traites
