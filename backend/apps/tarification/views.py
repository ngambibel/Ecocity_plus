"""Écran back-office de la tarification : fiches + file de validation (sous plancher).

Actions HTMX valider/refuser câblées sur les services (aucune règle métier ici).
"""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from apps.comptes.acces import assert_meme_ville, restreindre
from apps.core.backoffice import acteur_courant, adresse_ip
from apps.core.exceptions import ErreurMetier
from apps.tarification.models import FicheTarifaire, StatutFiche
from apps.tarification.services import refuser_fiche, valider_fiche

CHIP_FICHE = {
    StatutFiche.EN_ATTENTE: "warn",
    StatutFiche.VALIDEE: "ok",
    StatutFiche.REFUSEE: "bad",
}


def _ligne(fiche: FicheTarifaire) -> dict:
    zone = fiche.domicile.zone
    return {
        "fiche": fiche,
        "chip": CHIP_FICHE.get(fiche.statut, "mute"),
        "statut_label": StatutFiche(fiche.statut).label,
        "plancher": zone.prix_plancher if zone else None,
        "sous_plancher": zone is not None and fiche.montant_mensuel < zone.prix_plancher,
    }


def _fiche_qs():
    return FicheTarifaire.objects.select_related("domicile__client", "domicile__zone", "auteur")


def tarification_liste(request):
    fiches = restreindre(
        _fiche_qs(), acteur_courant(request), chemin="domicile__client__ville"
    ).order_by("-cree_le")
    ctx = {
        "lignes": [_ligne(f) for f in fiches],
        "total": fiches.count(),
        "en_attente": fiches.filter(statut=StatutFiche.EN_ATTENTE).count(),
    }
    return render(request, "tarification/liste.html", ctx)


def _rendre_ligne(request, fiche: FicheTarifaire):
    """Renvoie le fragment <tr> mis à jour (réponse HTMX) ou redirige vers la liste."""
    if request.headers.get("HX-Request"):
        return render(request, "tarification/_ligne.html", {"l": _ligne(fiche)})
    from django.shortcuts import redirect

    return redirect("tarification:liste")


@require_POST
def tarification_valider(request, pk):
    fiche = get_object_or_404(_fiche_qs(), pk=pk)
    assert_meme_ville(acteur_courant(request), fiche, chemin="domicile.client.ville")
    try:
        valider_fiche(fiche, par=acteur_courant(request), adresse_ip=adresse_ip(request))
    except ErreurMetier as exc:
        messages.error(request, exc.message)
    return _rendre_ligne(request, fiche)


@require_POST
def tarification_refuser(request, pk):
    fiche = get_object_or_404(_fiche_qs(), pk=pk)
    assert_meme_ville(acteur_courant(request), fiche, chemin="domicile.client.ville")
    motif = (
        request.headers.get("HX-Prompt") or request.POST.get("motif") or ""
    ).strip() or "refusé par l'administrateur"
    try:
        refuser_fiche(fiche, par=acteur_courant(request), motif=motif, adresse_ip=adresse_ip(request))
    except ErreurMetier as exc:
        messages.error(request, exc.message)
    return _rendre_ligne(request, fiche)
