"""Tâches Celery terrain : ordonnancement des tournées du lendemain (§4, veille 20 h)."""

from celery import shared_task


@shared_task(queue="lourd", ignore_result=True)
def ordonner_tournees_du_lendemain():
    """Calcule l'ordre de passage (v2) des tournées de demain. Lancée chaque soir à 20 h."""
    from apps.collectes.services import ordonner_tournees_du_jour

    rapport = ordonner_tournees_du_jour()
    return {"tournees": len(rapport), "gain_m": sum(r["gain_m"] for r in rapport)}


@shared_task(queue="lourd", ignore_result=True)
def purger_photos_expirees():
    """Supprime les photos de preuve au-delà de la rétention (tâche hebdomadaire, §9)."""
    from apps.collectes.retention import purger_photos

    return purger_photos()
