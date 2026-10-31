"""Tâches Celery des paiements : traitement webhook et réconciliation (§7.3-7.4)."""

from celery import shared_task

from apps.paiements.services import (
    rapprochement_nocturne,
    reconcilier_en_attente,
    traiter_evenement,
)


@shared_task(queue="critique", ignore_result=True)
def traiter_evenement_webhook(evenement_id: str):
    """Relit le statut chez le fournisseur et crédite (déclenché par le webhook)."""
    from apps.paiements.models import EvenementWebhook

    evenement = EvenementWebhook.objects.get(pk=evenement_id)
    return traiter_evenement(evenement)


@shared_task(queue="defaut", ignore_result=True)
def reconcilier_paiements():
    """Réconciliation périodique (toutes les 5 min)."""
    return reconcilier_en_attente()


@shared_task(queue="defaut", ignore_result=True)
def rapprochement_nocturne_task():
    """Rapprochement quotidien à 3 h 00."""
    return rapprochement_nocturne()
