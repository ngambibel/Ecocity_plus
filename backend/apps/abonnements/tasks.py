"""Tâches Celery des abonnements : relances quotidiennes (§7.4)."""

from celery import shared_task


@shared_task(queue="notifications", ignore_result=True)
def relances_quotidiennes():
    """Envoie les rappels J-5/J-2/J0 et avis de suspension dus (tâche de 8 h)."""
    from apps.abonnements.relances import traiter_relances

    return traiter_relances()
