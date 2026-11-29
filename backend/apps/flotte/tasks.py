"""Tâches Celery de la flotte (file « notifications »).

Déclenchées **après commit** par les services. Ici : prévenir les clients d'un domicile dont
le **programme de collecte a changé** après une modification des passages des tricycles.
"""

from celery import shared_task

_JOURS_COURTS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]


def _libelle_jours(jours) -> str:
    return " ".join(_JOURS_COURTS[j] for j in sorted(jours) if 0 <= j <= 6) or "aucun"


@shared_task(queue="notifications", ignore_result=True)
def notifier_programme_modifie(abonnement_ids):
    """Notifie par push (+ e-mail) les clients dont le programme de collecte a été recalculé."""
    from apps.abonnements.models import Abonnement
    from apps.comptes.models import Role, Utilisateur
    from apps.notifications.services import notifier

    abonnements = Abonnement.objects.filter(pk__in=abonnement_ids).select_related(
        "domicile", "domicile__zone", "domicile__client"
    )
    for abo in abonnements:
        client = abo.domicile.client
        destinataire = Utilisateur.objects.filter(
            telephone=client.telephone, role=Role.CLIENT, telephone_verifie=True
        ).first()
        if destinataire is None:
            continue
        zone = abo.domicile.zone
        contexte = {
            "client": client.nom,
            "domicile": abo.domicile.repere or "",
            "jours": _libelle_jours(zone.jours if zone else []),
        }
        try:
            notifier(destinataire, "programme_modifie", contexte)
        except Exception:  # noqa: BLE001 — une notification ne bloque jamais le métier
            pass
