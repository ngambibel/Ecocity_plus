"""Tâches Celery des notifications (file « notifications »).

Les événements métier déclenchent l'envoi en asynchrone, après commit (§9).
"""

from celery import shared_task

from apps.notifications.services import notifier


@shared_task(queue="notifications", ignore_result=True)
def notifier_async(destinataire_id: str, evenement: str, contexte: dict | None = None, canaux=None):
    """Enveloppe asynchrone de `notifier`, résolvant le destinataire par son id."""
    from apps.comptes.models import Utilisateur

    destinataire = Utilisateur.objects.get(pk=destinataire_id)
    notifier(destinataire, evenement, contexte or {}, canaux=canaux)
