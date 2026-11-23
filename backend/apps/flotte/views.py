"""Écran back-office flotte : fiches tricycles, pannes, pleins, maintenance — §8 (maquette Flotte)."""

from __future__ import annotations

from django.shortcuts import render

from apps.comptes.acces import restreindre
from apps.core.backoffice import acteur_courant
from apps.core.dates import aujourdhui
from apps.flotte.models import Maintenance, Panne, PleinCarburant, StatutTricycle, Tricycle
from apps.rapports.models import FaitTricycleMois

_ACCENTS = ["", "cy", "mint"]

_CHIP_STATUT = {
    StatutTricycle.DISPONIBLE: ("ok", "Disponible"),
    StatutTricycle.EN_PANNE: ("bad", "Hors service"),
    StatutTricycle.MAINTENANCE: ("warn", "Maintenance"),
    StatutTricycle.HORS_SERVICE: ("bad", "Hors service"),
}


def _plans_progres(tricycle):
    """Progression de chaque plan de maintenance du tricycle (km/jours depuis le dernier)."""
    auj = aujourdhui()
    plans = []
    for plan in tricycle.plans_maintenance.filter(actif=True):
        derniere = Maintenance.objects.filter(tricycle=tricycle, plan=plan).order_by("-date").first()
        pct, reste, unite, warn = 0, None, "", False
        if plan.seuil_km:
            km_depuis = tricycle.km - (derniere.km or 0 if derniere else 0)
            pct = min(100, round(100 * km_depuis / plan.seuil_km)) if plan.seuil_km else 0
            reste, unite = max(0, plan.seuil_km - km_depuis), "km"
        elif plan.seuil_jours:
            jours = (auj - derniere.date).days if derniere else plan.seuil_jours
            pct = min(100, round(100 * jours / plan.seuil_jours)) if plan.seuil_jours else 0
            reste, unite = max(0, plan.seuil_jours - jours), "j"
        warn = pct >= 90
        plans.append({"plan": plan, "pct": pct, "reste": reste, "unite": unite, "warn": warn, "depasse": pct >= 100})
    return plans


def flotte_liste(request):
    acteur = acteur_courant(request)
    auj = aujourdhui()
    annee, mois = (auj.year - 1, 12) if auj.month == 1 else (auj.year, auj.month - 1)
    faits = {
        f.tricycle_id: f
        for f in restreindre(
            FaitTricycleMois.objects.filter(annee=annee, mois=mois), acteur, chemin="tricycle__ville"
        )
    }
    tricycles = list(
        restreindre(Tricycle.objects.select_related("zone").order_by("code"), acteur, chemin="ville")
    )

    cartes = []
    for i, t in enumerate(tricycles):
        plans = _plans_progres(t)
        prochain = min(plans, key=lambda p: p["pct"] and -p["pct"] or 0, default=None)
        # Plan le plus avancé (plus proche de l'échéance) pour la barre.
        avance = max(plans, key=lambda p: p["pct"], default=None)
        chip_cls, chip_lbl = _CHIP_STATUT.get(t.statut, ("mute", t.get_statut_display()))
        cartes.append({
            "t": t, "accent": _ACCENTS[i % len(_ACCENTS)],
            "chip_cls": chip_cls, "chip_lbl": chip_lbl,
            "avance": avance, "prochain": prochain,
        })

    pannes = list(
        restreindre(
            Panne.objects.filter(resolue=False).select_related("tricycle", "tournee__zone"),
            acteur,
            chemin="tricycle__ville",
        )
    )
    pleins = list(
        restreindre(
            PleinCarburant.objects.select_related("tricycle", "par").order_by("-date", "-cree_le"),
            acteur,
            chemin="tricycle__ville",
        )[:8]
    )

    # Fiche détaillée : tricycle en panne sinon le premier.
    cible = next((t for t in tricycles if t.statut == StatutTricycle.EN_PANNE), tricycles[0] if tricycles else None)
    fiche = None
    if cible:
        fiche = {"t": cible, "fait": faits.get(cible.id), "plans": _plans_progres(cible)}

    return render(request, "flotte/liste.html", {
        "cartes": cartes,
        "total": len(cartes),
        "periode_label": f"{mois:02d}/{annee}",
        "pannes": pannes,
        "pleins": pleins,
        "fiche": fiche,
    })
