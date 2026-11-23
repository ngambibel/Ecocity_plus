"""Contexte global de la cloche de notifications du back-office.

Expose à chaque gabarit le nombre de notifications internes non lues de l'utilisateur
courant (et les plus récentes), pour l'en-tête (`base.html`).
"""

from __future__ import annotations

from apps.core.backoffice import acteur_courant
from apps.notifications.models import NotificationInterne


def cloche(request):
    acteur = acteur_courant(request)
    if acteur is None:
        return {"notifs_non_lues": 0, "notifs_recentes": []}
    qs = NotificationInterne.objects.filter(destinataire=acteur)
    return {
        "notifs_non_lues": qs.filter(lue=False).count(),
        "notifs_recentes": list(qs.order_by("-cree_le")[:6]),
    }
