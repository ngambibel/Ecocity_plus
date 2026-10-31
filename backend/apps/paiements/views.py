"""Écran back-office des paiements (Voie A : templates + HTMX).

Le superviseur encaisse un paiement **espèces** pour un domicile : l'action appelle le
service (aucune règle métier dans la vue), affiche le **reçu numéroté** et rafraîchit la
liste. Le reçu imprimable est accessible par son URL.
"""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.clients.models import Domicile, StatutCycleVie
from apps.core.backoffice import acteur_courant, adresse_ip
from apps.core.exceptions import ErreurMetier
from apps.paiements.models import MoyenPaiement, Paiement
from apps.paiements.services import encaisser_especes

#: Durées proposées (mois) — alignées sur DureeMois des abonnements.
_DUREES = [1, 3, 6]


def _domiciles_encaissables():
    """Domiciles auxquels on peut vendre un abonnement (hors résiliés)."""
    return (
        Domicile.objects.exclude(statut=StatutCycleVie.RESILIE)
        .select_related("client", "zone")
        .order_by("client__nom", "repere")
    )


def paiements_liste(request):
    paiements = (
        Paiement.objects.select_related("client", "domicile", "encaisse_par")
        .order_by("-cree_le")[:100]
    )
    ctx = {
        "paiements": paiements,
        "total": len(paiements),
        "domiciles": _domiciles_encaissables(),
        "durees": _DUREES,
    }
    return render(request, "paiements/liste.html", ctx)


@require_POST
def encaisser(request):
    domicile_id = request.POST.get("domicile") or ""
    try:
        duree = int(request.POST.get("duree_mois") or 1)
    except (TypeError, ValueError):
        duree = 1
    domicile = get_object_or_404(Domicile.objects.select_related("client"), pk=domicile_id)
    try:
        paiement, _abo, collectes = encaisser_especes(
            domicile=domicile,
            duree_mois=duree,
            encaisse_par=acteur_courant(request),
            adresse_ip=adresse_ip(request),
        )
        messages.success(
            request,
            f"Reçu {paiement.recu} — {paiement.montant} FCFA encaissés "
            f"({domicile.client.nom}). {len(collectes)} collecte(s) programmée(s).",
        )
        return redirect("paiements_web:recu", pk=paiement.pk)
    except ErreurMetier as exc:
        messages.error(request, exc.message)
        return redirect("paiements_web:liste")


def recu(request, pk):
    paiement = get_object_or_404(
        Paiement.objects.select_related("client", "domicile__zone", "encaisse_par", "abonnement"),
        pk=pk,
        moyen=MoyenPaiement.ESPECES,
    )
    return render(request, "paiements/recu.html", {"p": paiement})
