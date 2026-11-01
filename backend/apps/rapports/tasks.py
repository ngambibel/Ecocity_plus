"""Tâches Celery des rapports : agrégats nocturnes (2 h)."""

import datetime as dt

from celery import shared_task


@shared_task(queue="lourd", ignore_result=True)
def calculer_rapports_quotidiens():
    """Recalcule les faits de la veille + les rollups du mois courant (tâche de 2 h)."""
    from apps.core.dates import aujourdhui
    from apps.rapports.services import calculer_faits_jour, calculer_faits_mois

    hier = aujourdhui() - dt.timedelta(days=1)
    calculer_faits_jour(hier)
    calculer_faits_mois(hier.year, hier.month)
