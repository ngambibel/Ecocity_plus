"""Écrans back-office live : tournées, tournée en direct, file de décisions (superviseur)."""

from __future__ import annotations

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.collectes.models import DecisionAbsence, DecisionAbsenceCollecte
from apps.collectes.services import decider_absence
from apps.core.backoffice import acteur_courant, adresse_ip
from apps.core.exceptions import ErreurMetier
from apps.planification.models import CollectePlanifiee, StatutCollecte, Tournee

CHIP_COLLECTE = {
    StatutCollecte.PLANIFIEE: "mute",
    StatutCollecte.EFFECTUEE: "ok",
    StatutCollecte.MANQUEE: "bad",
    StatutCollecte.ANNULEE_FERIE: "warn",
    StatutCollecte.RETIREE_ABSENCE: "vio",
}


def tournees_liste(request):
    tournees = (
        Tournee.objects.select_related("zone", "collecteur")
        .annotate(
            n_total=Count("collectes"),
            n_faites=Count("collectes", filter=Q(collectes__statut=StatutCollecte.EFFECTUEE)),
            n_manquees=Count("collectes", filter=Q(collectes__statut=StatutCollecte.MANQUEE)),
        )
        .order_by("-date", "zone__code")[:100]
    )
    lignes = [
        {"t": t, "avancement": round(100 * t.n_faites / t.n_total) if t.n_total else 0}
        for t in tournees
    ]
    return render(request, "tournees/liste.html", {"lignes": lignes, "total": len(lignes)})


def tournee_live(request, pk):
    tournee = get_object_or_404(Tournee.objects.select_related("zone", "collecteur"), pk=pk)
    collectes = (
        CollectePlanifiee.objects.filter(tournee=tournee)
        .select_related("domicile__client")
        .order_by("ordre", "date_effective")
    )
    lignes = [{"c": c, "chip": CHIP_COLLECTE.get(c.statut, "mute")} for c in collectes]
    faites = sum(1 for c in collectes if c.statut == StatutCollecte.EFFECTUEE)
    ctx = {
        "tournee": tournee,
        "lignes": lignes,
        "total": len(lignes),
        "faites": faites,
        "avancement": round(100 * faites / len(lignes)) if lignes else 0,
    }
    return render(request, "tournees/live.html", ctx)


def _ligne_decision(dec: DecisionAbsence) -> dict:
    return {"d": dec, "collecte": dec.passage.collecte, "domicile": dec.passage.collecte.domicile}


def decisions_liste(request):
    en_attente = (
        DecisionAbsence.objects.filter(decide_le__isnull=True)
        .select_related("passage__collecte__domicile__client")
        .order_by("cree_le")
    )
    lignes = [_ligne_decision(d) for d in en_attente]
    return render(request, "decisions/liste.html", {"lignes": lignes, "total": len(lignes)})


@require_POST
def decision_trancher(request, pk):
    decision = get_object_or_404(
        DecisionAbsence.objects.select_related("passage__collecte__domicile__client"), pk=pk
    )
    choix = request.POST.get("choix")
    if choix not in DecisionAbsenceCollecte.values:
        messages.error(request, "Décision invalide.")
    else:
        try:
            decider_absence(decision, choix=choix, par=acteur_courant(request), adresse_ip=adresse_ip(request))
        except ErreurMetier as exc:
            messages.error(request, exc.message)
    if request.headers.get("HX-Request"):
        # La ligne disparaît de la file (décision prise) : on renvoie un fragment vide.
        return render(request, "decisions/_vide.html", {"d": decision, "choix": choix})
    return redirect("collectes_web:decisions")
