"""Écran back-office flotte : fiches tricycles (coût au km, conso) — §8."""

from __future__ import annotations

from django.shortcuts import render

from apps.core.dates import aujourdhui
from apps.flotte.models import Panne, Tricycle
from apps.rapports.models import FaitTricycleMois


def flotte_liste(request):
    auj = aujourdhui()
    annee, mois = (auj.year - 1, 12) if auj.month == 1 else (auj.year, auj.month - 1)
    faits = {f.tricycle_id: f for f in FaitTricycleMois.objects.filter(annee=annee, mois=mois)}
    tricycles = Tricycle.objects.select_related("zone").order_by("code")
    lignes = [{"tri": t, "fait": faits.get(t.id)} for t in tricycles]
    ctx = {
        "lignes": lignes,
        "total": len(lignes),
        "periode_label": f"{mois:02d}/{annee}",
        "pannes": Panne.objects.filter(resolue=False).select_related("tricycle"),
    }
    return render(request, "flotte/liste.html", ctx)
