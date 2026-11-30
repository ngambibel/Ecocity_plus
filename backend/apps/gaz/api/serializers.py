"""Sérialisation (fonctions → dicts) de la livraison de gaz, au style du projet."""

from __future__ import annotations

from apps.gaz.models import CommandeGaz, DepotPartenaire


def commande_resume(c: CommandeGaz) -> dict:
    return {
        "id": str(c.pk),
        "domicile_id": str(c.domicile_id),
        "format": c.format,
        "format_libelle": c.get_format_display(),
        "quantite": c.quantite,
        "montant": c.montant,
        "prix_gaz": c.prix_unitaire * c.quantite,
        "frais_livraison": c.frais_livraison,
        "livraison_offerte": c.livraison_offerte,
        "avec_echange": c.avec_echange,
        "reglement": c.reglement,
        "reglement_libelle": c.get_reglement_display(),
        "statut": c.statut,
        "statut_libelle": c.get_statut_display(),
        "depot": c.depot.nom if c.depot_id else None,
        "paiement_reference": c.paiement.reference_interne if c.paiement_id else None,
        "cree_le": c.cree_le.isoformat(),
        "livree_le": c.livree_le.isoformat() if c.livree_le else None,
    }


def commande_pour_livreur(c: CommandeGaz, *, user=None) -> dict:
    """Commande vue par le livreur : avec position GPS du domicile pour naviguer.

    `a_moi` indique si la commande est assignée au livreur courant (pilote l'enchaînement
    prendre → enlever → livrer côté interface)."""
    data = commande_resume(c)
    data.update({
        "client": c.client.nom,
        "domicile": c.domicile.repere or "",
        "lat": c.domicile.position.y,
        "lng": c.domicile.position.x,
        "precision_gps": c.domicile.precision_gps,
        "depot_id": str(c.depot_id) if c.depot_id else None,
        "a_encaisser": c.montant if c.paiement_a_la_livraison else 0,
        "a_moi": bool(user is not None and c.livreur_id == user.pk),
    })
    return data


def depot_resume(d: DepotPartenaire) -> dict:
    return {
        "id": str(d.pk),
        "nom": d.nom,
        "adresse": d.adresse,
        "telephone": d.telephone,
        "lat": d.position.y,
        "lng": d.position.x,
        "stocks": [
            {
                "format": s.format,
                "format_libelle": s.get_format_display(),
                "quantite": s.quantite,
                "prix_unitaire": s.prix_unitaire,
            }
            for s in d.stocks.filter(actif=True)
        ],
    }
