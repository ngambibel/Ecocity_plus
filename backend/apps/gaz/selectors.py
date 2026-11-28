"""Sélecteurs (lecture) de la livraison de gaz, cloisonnés par ville côté serveur."""

from __future__ import annotations

from apps.comptes.acces import restreindre
from apps.gaz.models import CommandeGaz, DepotPartenaire, StatutCommande, StockBouteille
from apps.integrations import registry


def depots_pour(user):
    """Dépôts partenaires actifs visibles par l'acteur (sa ville)."""
    qs = DepotPartenaire.objects.filter(actif=True).select_related("ville")
    return restreindre(qs, user, chemin="ville").order_by("nom")


def stock_disponible(ville, *, format: str | None = None):
    """Lignes de stock actives avec quantité disponible dans une ville (option : un format)."""
    qs = (
        StockBouteille.objects.filter(depot__ville=ville, depot__actif=True, actif=True, quantite__gt=0)
        .select_related("depot")
    )
    if format:
        qs = qs.filter(format=format)
    return qs.order_by("format", "prix_unitaire")


def prix_par_format(ville) -> list[dict]:
    """Meilleur prix disponible par format dans la ville (pour l'écran de commande client)."""
    vus: dict[str, dict] = {}
    for s in stock_disponible(ville):
        if s.format not in vus:  # trié par prix croissant → le 1er vu est le moins cher
            vus[s.format] = {
                "format": s.format,
                "format_libelle": s.get_format_display(),
                "prix_unitaire": s.prix_unitaire,
            }
    return list(vus.values())


def commandes_du_livreur(user, *, position: tuple[float, float] | None = None) -> list[CommandeGaz]:
    """File des commandes à traiter par le livreur (sa ville), triées par proximité si `position`.

    `position` = (lat, lng) du livreur. Réutilise le port d'itinéraire (plus proche voisin) déjà
    utilisé par les tournées de collecte. Sans position, tri par ancienneté (plus ancienne d'abord).
    """
    qs = (
        CommandeGaz.objects.filter(
            statut__in=[StatutCommande.A_LIVRER, StatutCommande.EN_COURS]
        )
        .select_related("client", "domicile", "depot")
    )
    commandes = list(restreindre(qs, user, chemin="client__ville").order_by("cree_le"))
    if position is None or not commandes:
        return commandes

    arrets = [(c.domicile.position.y, c.domicile.position.x) for c in commandes]
    ordre = registry.passerelle("itineraire").ordonner(depart=position, arrets=arrets)
    return [commandes[i] for i in ordre]


def commandes_du_client(utilisateur_client):
    """Commandes de gaz du compte client (lien par téléphone prouvé), récentes d'abord."""
    from apps.clients.services import domiciles_du_compte

    domiciles = domiciles_du_compte(utilisateur_client)
    return (
        CommandeGaz.objects.filter(domicile__in=domiciles)
        .select_related("depot", "paiement")
        .order_by("-cree_le")
    )
