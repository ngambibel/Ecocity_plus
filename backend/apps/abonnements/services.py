"""Services des abonnements : calcul de période (semi-ouverte) et création au tarif figé."""

from __future__ import annotations

import datetime as dt

from django.db import transaction
from django.db.backends.postgresql.psycopg_any import DateRange

from apps.abonnements.models import Abonnement, DureeMois, StatutAbonnement
from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurValidation
from apps.tarification.services import fiche_en_vigueur

#: Longueur conventionnelle d'un mois d'abonnement (scénario §5 : ~30 jours).
JOURS_PAR_MOIS = 30

#: Remises commerciales multi-mois (Étape 9) : % de réduction selon la durée payée d'avance.
REMISES_DUREE = {1: 0, 3: 5, 6: 10}


def montant_theorique(fiche, duree_mois: int) -> int:
    """Montant dû pour `duree_mois` au tarif de la fiche : remise de la fiche **puis** remise
    multi-mois (cumulées). Entier FCFA. (Les avoirs sont déduits au moment du paiement.)"""
    brut = fiche.montant_mensuel * duree_mois
    apres_fiche = brut * (100 - fiche.remise_pct) / 100
    remise_duree = REMISES_DUREE.get(duree_mois, 0)
    return round(apres_fiche * (100 - remise_duree) / 100)


def _abonnement_courant(domicile, le: dt.date) -> Abonnement | None:
    """Abonnement actif du domicile couvrant encore `le` (fin exclusive > le)."""
    return (
        Abonnement.objects.filter(
            domicile=domicile, statut=StatutAbonnement.ACTIF, periode__endswith__gt=le
        )
        .order_by("-periode")
        .first()
    )


def calculer_periode(domicile, duree_mois: int, date_paiement: dt.date) -> DateRange:
    """Période [début, fin) : si un abonnement court encore, on enchaîne (aucun jour perdu) ;
    sinon on démarre au lendemain du paiement (jours de grâce non dus, §10)."""
    courant = _abonnement_courant(domicile, date_paiement)
    debut = courant.periode.upper if courant else date_paiement + dt.timedelta(days=1)
    fin = debut + dt.timedelta(days=JOURS_PAR_MOIS * duree_mois)
    return DateRange(debut, fin)  # semi-ouvert [début, fin)


@transaction.atomic
def creer_abonnement(*, domicile, duree_mois: int = DureeMois.UN, date_paiement: dt.date | None = None) -> Abonnement:
    """Crée un abonnement au **tarif figé** (fiche en vigueur) pour le domicile.

    Ne génère pas le programme ni ne change le statut du domicile : c'est l'orchestration
    `planification.souscrire` qui enchaîne (couche au-dessus). Lève si aucun tarif validé.
    """
    if duree_mois not in DureeMois.values:
        raise ErreurValidation(f"Durée invalide : {duree_mois} (attendu 1, 3 ou 6 mois).")
    date_paiement = date_paiement or aujourdhui()

    fiche = fiche_en_vigueur(domicile, le=date_paiement)
    if fiche is None:
        raise ErreurValidation("Aucun tarif validé en vigueur pour ce domicile.")

    tarif_mensuel = fiche.montant_mensuel
    montant = montant_theorique(fiche, duree_mois)

    return Abonnement.objects.create(
        domicile=domicile,
        client=domicile.client,
        periode=calculer_periode(domicile, duree_mois, date_paiement),
        montant=montant,
        tarif_mensuel=tarif_mensuel,
        duree_mois=duree_mois,
        statut=StatutAbonnement.ACTIF,
    )
