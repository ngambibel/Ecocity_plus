"""Écrans back-office des rapports : tableau de bord du jour + rentabilité (§8/§9)."""

from __future__ import annotations

import datetime as dt

from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import render

from apps.collectes.models import DecisionAbsence, Passage, StatutPassage
from apps.core.dates import aujourdhui
from apps.flotte.models import StatutTricycle, Tricycle
from apps.paiements.models import MoyenPaiement, Paiement, StatutPaiement
from apps.planification.models import StatutCollecte, StatutTournee, Tournee
from apps.rapports.models import FaitZoneMois
from apps.reclamations.models import Reclamation, StatutReclamation


def tableau_de_bord(request):
    """Tableau de bord du jour : tournées, incidents, pannes, paiements reçus."""
    jour = aujourdhui()
    tournees = (
        Tournee.objects.filter(date=jour)
        .select_related("zone", "collecteur", "tricycle")
        .annotate(
            n_total=Count("collectes"),
            n_faites=Count("collectes", filter=Q(collectes__statut=StatutCollecte.EFFECTUEE)),
        )
        .order_by("zone__code")
    )
    lignes = [
        {"t": t, "avancement": round(100 * t.n_faites / t.n_total) if t.n_total else 0}
        for t in tournees
    ]
    incidents = (
        Reclamation.objects.filter(statut=StatutReclamation.OUVERTE).count()
        + DecisionAbsence.objects.filter(decide_le__isnull=True).count()
    )
    passages_incident = (
        Passage.objects.filter(recu_le__date=jour).exclude(statut=StatutPassage.COLLECTE).count()
    )
    paiements_jour = Paiement.objects.filter(
        statut=StatutPaiement.CONFIRME, cree_le__date=jour
    ).aggregate(total=Sum("montant"), n=Count("id"))
    ctx = {
        "jour": jour,
        "lignes": lignes,
        "n_tournees": len(lignes),
        "en_cours": sum(1 for x in lignes if x["t"].statut == StatutTournee.EN_COURS),
        "incidents": incidents,
        "passages_incident": passages_incident,
        "pannes": Tricycle.objects.filter(statut=StatutTricycle.EN_PANNE).select_related("zone"),
        "paiements_total": paiements_jour["total"] or 0,
        "paiements_n": paiements_jour["n"] or 0,
    }
    return render(request, "tableau_de_bord.html", ctx)


def rentabilite(request):
    """Indicateurs de rentabilité par zone (dernier mois complet) — §9."""
    auj = aujourdhui()
    annee, mois = (auj.year - 1, 12) if auj.month == 1 else (auj.year, auj.month - 1)
    faits = (
        FaitZoneMois.objects.filter(annee=annee, mois=mois)
        .select_related("zone")
        .order_by("zone__code")
    )
    lignes = []
    for f in faits:
        collectes = f.n_effectuees + f.n_manquees
        lignes.append({
            "f": f,
            "realisation": round(100 * f.n_effectuees / collectes) if collectes else 0,
            "cout_collecte": round(f.cout_total / f.n_effectuees) if f.n_effectuees else 0,
        })
    totaux = {
        "revenu": sum(x["f"].revenu for x in lignes),
        "cout": sum(x["f"].cout_total for x in lignes),
        "marge": sum(x["f"].marge for x in lignes),
    }
    # Impayés : paiements Mobile Money non aboutis ; réclamations ouvertes.
    impayes = Paiement.objects.filter(
        moyen=MoyenPaiement.MOBILE_MONEY,
        statut__in=[StatutPaiement.EN_ATTENTE, StatutPaiement.ECHOUE],
    ).count()
    ctx = {
        "lignes": lignes,
        "totaux": totaux,
        "periode": dt.date(annee, mois, 1),
        "impayes": impayes,
        "reclamations_ouvertes": Reclamation.objects.filter(statut=StatutReclamation.OUVERTE).count(),
    }
    return render(request, "rapports/rentabilite.html", ctx)


def exports(request):
    """Page des exports : choix du mois et du format, puis téléchargement."""
    auj = aujourdhui()
    annee, mois = (auj.year - 1, 12) if auj.month == 1 else (auj.year, auj.month - 1)
    return render(request, "rapports/exports.html", {"annee": annee, "mois": mois})


def telecharger_export(request):
    """Génère et renvoie l'export (Excel/PDF) de la rentabilité par zone pour un mois."""
    from apps.rapports.exports import export_zones_mois_excel, export_zones_mois_pdf

    try:
        annee = int(request.GET.get("annee"))
        mois = int(request.GET.get("mois"))
    except (TypeError, ValueError):
        auj = aujourdhui()
        annee, mois = auj.year, auj.month
    fmt = request.GET.get("format", "excel")
    if fmt == "pdf":
        contenu = export_zones_mois_pdf(annee, mois)
        ctype, ext = "application/pdf", "pdf"
    else:
        contenu = export_zones_mois_excel(annee, mois)
        ctype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    reponse = HttpResponse(contenu, content_type=ctype)
    reponse["Content-Disposition"] = f'attachment; filename="zones-{annee}-{mois:02d}.{ext}"'
    return reponse
