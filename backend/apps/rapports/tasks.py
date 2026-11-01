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


@shared_task(queue="lourd")
def exporter_zones_mois(annee: int, mois: int, format: str = "excel") -> str:
    """Génère l'export (Excel/PDF) de la rentabilité par zone et l'enregistre. Renvoie le chemin."""
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage

    from apps.rapports.exports import export_zones_mois_excel, export_zones_mois_pdf

    if format == "pdf":
        contenu, ext = export_zones_mois_pdf(annee, mois), "pdf"
    else:
        contenu, ext = export_zones_mois_excel(annee, mois), "xlsx"
    chemin = f"exports/zones-{annee}-{mois:02d}.{ext}"
    if default_storage.exists(chemin):
        default_storage.delete(chemin)
    return default_storage.save(chemin, ContentFile(contenu))


@shared_task(queue="defaut", ignore_result=True)
def decision_marge_negative_mensuelle():
    """Signale les zones en marge négative deux mois de suite (tâche mensuelle)."""
    from apps.core.dates import aujourdhui
    from apps.rapports.services import _mois_precedent, zones_marge_negative_deux_mois

    auj = aujourdhui()
    annee, mois = _mois_precedent(auj.year, auj.month)  # dernier mois complet
    zones = zones_marge_negative_deux_mois(annee, mois)
    if zones:
        from apps.paiements.services import _alerter_superviseurs

        _alerter_superviseurs(
            "zones_marge_negative", {"zones": ", ".join(z.code for z in zones), "mois": f"{mois:02d}/{annee}"}
        )
    return [z.code for z in zones]
