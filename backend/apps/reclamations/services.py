"""Services des réclamations : ouverture (24 h), décision (48 h), avoir au prorata."""

from __future__ import annotations

import datetime as dt

from django.db import transaction

from apps.abonnements.models import Avoir
from apps.core.dates import aujourdhui, maintenant
from apps.core.exceptions import ErreurConflit
from apps.planification.models import CollectePlanifiee, StatutCollecte
from apps.reclamations.models import Reclamation, StatutReclamation

#: Délai pendant lequel une collecte reste contestable (jours).
DELAI_CONTESTATION_JOURS = 1
#: Délai de décision du superviseur.
DELAI_DECISION = dt.timedelta(hours=48)

#: Collectes « réelles » d'une période pour le prorata (effectuées + manquées).
_REELLES = (StatutCollecte.EFFECTUEE, StatutCollecte.MANQUEE)


def valeur_collecte(collecte: CollectePlanifiee) -> int:
    """Valeur d'une collecte = montant de l'abonnement ÷ collectes réelles de la période (§4)."""
    abonnement = collecte.abonnement
    if abonnement is None:
        return 0
    reelles = CollectePlanifiee.objects.filter(abonnement=abonnement, statut__in=_REELLES).count()
    return round(abonnement.montant / max(reelles, 1))


@transaction.atomic
def creer_reclamation(*, collecte: CollectePlanifiee, par, motif: str, passage=None) -> Reclamation:
    """Ouvre une réclamation si la collecte est encore contestable (< 24 h). Échéance : +48 h."""
    if (aujourdhui() - collecte.date_effective).days > DELAI_CONTESTATION_JOURS:
        raise ErreurConflit("Délai de contestation dépassé (24 h).")
    return Reclamation.objects.create(
        client=collecte.domicile.client,
        collecte=collecte,
        passage=passage,
        motif=motif,
        echeance=maintenant() + DELAI_DECISION,
    )


@transaction.atomic
def decider_reclamation(reclamation: Reclamation, *, accepter: bool, par=None, commentaire: str = "") -> Reclamation:
    """Tranche une réclamation ouverte. Acceptée → avoir au prorata crédité au client."""
    if reclamation.statut != StatutReclamation.OUVERTE:
        raise ErreurConflit("Réclamation déjà tranchée.")

    if accepter:
        montant = valeur_collecte(reclamation.collecte)
        if montant > 0:
            reclamation.avoir = Avoir.objects.create(
                client=reclamation.client, montant=montant,
                motif=f"Réclamation acceptée — collecte {reclamation.collecte.date_effective}",
                cree_par=par,
            )
            reclamation.montant_avoir = montant
        reclamation.statut = StatutReclamation.ACCEPTEE
    else:
        reclamation.statut = StatutReclamation.REJETEE

    reclamation.decide_par = par
    reclamation.decide_le = maintenant()
    reclamation.commentaire = commentaire
    reclamation.save(
        update_fields=["statut", "avoir", "montant_avoir", "decide_par", "decide_le", "commentaire", "modifie_le"]
    )
    return reclamation
