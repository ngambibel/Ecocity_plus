"""Tâches Celery de la livraison de gaz (file « notifications »).

Déclenchées **après commit** (`transaction.on_commit`) par les services, pour que la
notification ne parte que si la commande est réellement enregistrée (§9).
"""

from celery import shared_task


@shared_task(queue="notifications", ignore_result=True)
def notifier_commande_gaz(commande_id: str):
    """Prévient le personnel de la ville (gérants, agents, livreurs) d'une commande à livrer."""
    from apps.gaz.models import CommandeGaz
    from apps.gaz.notifications import notifier_nouvelle_commande

    commande = (
        CommandeGaz.objects.select_related("client", "client__ville", "domicile")
        .filter(pk=commande_id)
        .first()
    )
    if commande is not None:
        notifier_nouvelle_commande(commande)
