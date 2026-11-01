"""Écran back-office : file des réclamations + décision (§8)."""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.backoffice import acteur_courant
from apps.core.exceptions import ErreurMetier
from apps.reclamations.models import Reclamation, StatutReclamation
from apps.reclamations.services import decider_reclamation


def reclamations_liste(request):
    ouvertes = (
        Reclamation.objects.filter(statut=StatutReclamation.OUVERTE)
        .select_related("client", "collecte__domicile")
        .order_by("echeance")
    )
    recentes = (
        Reclamation.objects.exclude(statut=StatutReclamation.OUVERTE)
        .select_related("client")
        .order_by("-decide_le")[:50]
    )
    return render(
        request,
        "reclamations/liste.html",
        {"ouvertes": ouvertes, "n_ouvertes": ouvertes.count(), "recentes": recentes},
    )


@require_POST
def reclamation_trancher(request, pk):
    reclamation = get_object_or_404(Reclamation, pk=pk)
    choix = request.POST.get("choix")
    if choix not in {"accepter", "rejeter"}:
        messages.error(request, "Décision invalide.")
    else:
        try:
            decider_reclamation(
                reclamation, accepter=(choix == "accepter"), par=acteur_courant(request),
                commentaire=request.POST.get("commentaire", ""),
            )
            messages.success(request, "Réclamation tranchée.")
        except ErreurMetier as exc:
            messages.error(request, exc.message)
    return redirect("reclamations_web:liste")
