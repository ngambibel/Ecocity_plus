"""Écran back-office : file des réclamations + décision (§8, maquette Réclamations)."""

from __future__ import annotations

from django.contrib import messages
from django.db.models import Avg, Count, F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.comptes.acces import assert_meme_ville, restreindre
from apps.core.backoffice import acteur_courant
from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurMetier
from apps.reclamations.models import Reclamation, StatutReclamation
from apps.reclamations.services import decider_reclamation, valeur_collecte

_DELAI_SECONDES = 48 * 3600


def _ligne_ouverte(r, maintenant):
    restant = (r.echeance - maintenant).total_seconds()
    pct = min(100, max(0, round(100 * (1 - restant / _DELAI_SECONDES))))
    heures = max(0, round(restant / 3600))
    return {"r": r, "heures": heures, "pct": pct, "urgent": restant < 6 * 3600}


def reclamations_liste(request):
    acteur = acteur_courant(request)
    maintenant = timezone.now()
    reclamations_ville = restreindre(Reclamation.objects, acteur, chemin="client__ville")
    ouvertes = list(
        reclamations_ville.filter(statut=StatutReclamation.OUVERTE)
        .select_related("client", "collecte__domicile__zone", "passage")
        .order_by("echeance")
    )
    lignes = [_ligne_ouverte(r, maintenant) for r in ouvertes]
    recentes = list(
        reclamations_ville.exclude(statut=StatutReclamation.OUVERTE)
        .select_related("client", "collecte__domicile__zone")
        .order_by("-decide_le")[:30]
    )

    # KPIs.
    decidees = reclamations_ville.exclude(statut=StatutReclamation.OUVERTE)
    n_dec = decidees.count()
    n_fondees = decidees.filter(statut=StatutReclamation.ACCEPTEE).count()
    delai = (
        decidees.filter(decide_le__isnull=False)
        .aggregate(m=Avg(F("decide_le") - F("cree_le")))["m"]
    )
    delai_h = round(delai.total_seconds() / 3600) if delai else 0
    auj = aujourdhui()
    avoirs_mois = (
        reclamations_ville.filter(
            statut=StatutReclamation.ACCEPTEE, decide_le__year=auj.year, decide_le__month=auj.month
        ).aggregate(s=Sum("montant_avoir"), n=Count("id"))
    )

    # Détail de la première réclamation ouverte (preuves).
    selection = None
    if ouvertes:
        r = ouvertes[0]
        selection = {
            "r": r,
            "passage": r.passage,
            "avoir_estime": valeur_collecte(r.collecte),
            "ligne": lignes[0],
        }

    return render(request, "reclamations/liste.html", {
        "lignes": lignes,
        "n_ouvertes": len(lignes),
        "urgentes": sum(1 for x in lignes if x["urgent"]),
        "recentes": recentes,
        "delai_h": delai_h,
        "fondees_pct": round(100 * n_fondees / n_dec, 1) if n_dec else 0,
        "avoirs_mois": avoirs_mois["s"] or 0,
        "avoirs_n": avoirs_mois["n"] or 0,
        "selection": selection,
    })


@require_POST
def reclamation_trancher(request, pk):
    reclamation = get_object_or_404(Reclamation, pk=pk)
    assert_meme_ville(acteur_courant(request), reclamation, chemin="client.ville")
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
