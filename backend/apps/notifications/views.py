"""Écran back-office : centre de notifications (la « cloche »).

Les notifications internes sont créées pour les administrateurs (ex. auto-inscription
d'un prospect). Cet écran les liste et permet de les marquer comme lues.
"""

from __future__ import annotations

from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.core.backoffice import acteur_courant
from apps.notifications.models import NotificationInterne


def _mes_notifications(request):
    acteur = acteur_courant(request)
    if acteur is None:
        return NotificationInterne.objects.none()
    return NotificationInterne.objects.filter(destinataire=acteur)


def liste(request):
    notifs = list(_mes_notifications(request).order_by("-cree_le")[:100])
    non_lues = sum(1 for n in notifs if not n.lue)
    return render(request, "notifications/liste.html", {"notifs": notifs, "non_lues": non_lues})


@require_POST
def marquer_lue(request, pk):
    _mes_notifications(request).filter(pk=pk).update(lue=True)
    return redirect(request.POST.get("suite") or "notifications_web:liste")


@require_POST
def tout_marquer_lu(request):
    _mes_notifications(request).filter(lue=False).update(lue=True)
    return redirect("notifications_web:liste")
