"""Écrans back-office live : tournées, tournée en direct, file de décisions (superviseur)."""

from __future__ import annotations

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.collectes.models import DecisionAbsence, DecisionAbsenceCollecte
from apps.collectes.services import decider_absence
from apps.comptes.acces import assert_meme_ville, restreindre
from apps.comptes.models import Role, Utilisateur
from apps.core.backoffice import acteur_courant, adresse_ip
from apps.core.exceptions import ErreurMetier
from apps.planification.models import CollectePlanifiee, StatutCollecte, Tournee
from apps.planification.services import (
    affecter_collecteur,
    capacite_depassee,
    retirer_collecteur,
)

CHIP_COLLECTE = {
    StatutCollecte.PLANIFIEE: "mute",
    StatutCollecte.EFFECTUEE: "ok",
    StatutCollecte.MANQUEE: "bad",
    StatutCollecte.ANNULEE_FERIE: "warn",
    StatutCollecte.RETIREE_ABSENCE: "vio",
}


#: Les arrêts « actifs » (planifiés/effectués/manqués) comptent pour la charge de la tournée.
_ARRETS_ACTIFS = Q(
    collectes__statut__in=[StatutCollecte.PLANIFIEE, StatutCollecte.EFFECTUEE, StatutCollecte.MANQUEE]
)


def _collecteurs_actifs(acteur=None):
    """Collecteurs actifs visibles par l'acteur (cloisonnés à sa ville)."""
    return restreindre(
        Utilisateur.objects.filter(role=Role.COLLECTEUR, is_active=True).order_by("nom", "telephone"),
        acteur,
        chemin="ville",
    )


def _ligne_tournee(t) -> dict:
    return {
        "t": t,
        "avancement": round(100 * t.n_faites / t.n_total) if t.n_total else 0,
        "n_actifs": t.n_actifs,
        "capacite": t.zone.capacite_cible,
        "depassee": capacite_depassee(t.n_actifs, t.zone.capacite_cible),
    }


def tournees_liste(request):
    acteur = acteur_courant(request)
    tournees = restreindre(
        Tournee.objects.select_related("zone", "collecteur")
        .annotate(
            n_total=Count("collectes"),
            n_actifs=Count("collectes", filter=_ARRETS_ACTIFS),
            n_faites=Count("collectes", filter=Q(collectes__statut=StatutCollecte.EFFECTUEE)),
            n_manquees=Count("collectes", filter=Q(collectes__statut=StatutCollecte.MANQUEE)),
        )
        .order_by("-date", "zone__code"),
        acteur,
        chemin="zone__ville",
    )[:100]
    lignes = [_ligne_tournee(t) for t in tournees]
    ctx = {
        "lignes": lignes,
        "total": len(lignes),
        "collecteurs": _collecteurs_actifs(acteur),
        "n_depassees": sum(1 for ligne in lignes if ligne["depassee"]),
    }
    return render(request, "tournees/liste.html", ctx)


@require_POST
def tournee_affecter(request, pk):
    acteur = acteur_courant(request)
    tournee = get_object_or_404(Tournee.objects.select_related("zone", "collecteur"), pk=pk)
    assert_meme_ville(acteur, tournee, chemin="zone.ville")
    collecteur_id = request.POST.get("collecteur") or ""
    try:
        if collecteur_id:
            collecteur = get_object_or_404(Utilisateur, pk=collecteur_id)
            assert_meme_ville(acteur, collecteur, chemin="ville")
            affecter_collecteur(
                tournee, collecteur, acteur=acteur_courant(request), adresse_ip=adresse_ip(request)
            )
        else:
            retirer_collecteur(tournee, acteur=acteur_courant(request), adresse_ip=adresse_ip(request))
    except ErreurMetier as exc:
        messages.error(request, exc.message)
    if request.headers.get("HX-Request"):
        # Relecture annotée pour rafraîchir la ligne (charge + collecteur).
        t = (
            Tournee.objects.select_related("zone", "collecteur")
            .annotate(
                n_total=Count("collectes"),
                n_actifs=Count("collectes", filter=_ARRETS_ACTIFS),
                n_faites=Count("collectes", filter=Q(collectes__statut=StatutCollecte.EFFECTUEE)),
                n_manquees=Count("collectes", filter=Q(collectes__statut=StatutCollecte.MANQUEE)),
            )
            .get(pk=pk)
        )
        ctx = {"l": _ligne_tournee(t), "collecteurs": _collecteurs_actifs(acteur)}
        return render(request, "tournees/_ligne.html", ctx)
    # Formulaire classique (écran live) : on revient sur la page d'origine pour voir les messages.
    return redirect(request.META.get("HTTP_REFERER") or "collectes_web:tournees")


def tournee_live(request, pk):
    acteur = acteur_courant(request)
    tournee = get_object_or_404(Tournee.objects.select_related("zone", "collecteur"), pk=pk)
    assert_meme_ville(acteur, tournee, chemin="zone.ville")
    collectes = (
        CollectePlanifiee.objects.filter(tournee=tournee)
        .select_related("domicile__client")
        .order_by("ordre", "date_effective")
    )
    lignes = [{"c": c, "chip": CHIP_COLLECTE.get(c.statut, "mute")} for c in collectes]
    faites = sum(1 for c in collectes if c.statut == StatutCollecte.EFFECTUEE)
    statuts_actifs = {StatutCollecte.PLANIFIEE, StatutCollecte.EFFECTUEE, StatutCollecte.MANQUEE}
    n_actifs = sum(1 for c in collectes if c.statut in statuts_actifs)

    from apps.collectes.models import MethodePassage, Passage, StatutPassage, VidageDecharge
    from apps.flotte.models import PleinCarburant

    prise = getattr(tournee, "prise_service", None)
    km = (prise.km_arrivee - prise.km_depart) if prise and prise.km_arrivee is not None else None
    passages_qs = (
        Passage.objects.filter(collecte__tournee=tournee)
        .select_related("collecte__domicile__client")
        .order_by("-recu_le")
    )
    passages = list(passages_qs[:8])
    n_passages = passages_qs.count()
    n_collecte = passages_qs.filter(statut=StatutPassage.COLLECTE).count()
    n_photo = passages_qs.filter(statut=StatutPassage.COLLECTE, methode=MethodePassage.PHOTO).count()
    pleins = []
    if tournee.tricycle_id:
        pleins = list(PleinCarburant.objects.filter(tricycle=tournee.tricycle, date=tournee.date))
    incidents_absent = DecisionAbsence.objects.filter(
        passage__collecte__tournee=tournee, decide_le__isnull=True
    ).count()

    ctx = {
        "tournee": tournee,
        "lignes": lignes,
        "total": len(lignes),
        "faites": faites,
        "avancement": round(100 * faites / len(lignes)) if lignes else 0,
        "n_actifs": n_actifs,
        "capacite": tournee.zone.capacite_cible,
        "depassee": capacite_depassee(n_actifs, tournee.zone.capacite_cible),
        "collecteurs": _collecteurs_actifs(acteur),
        "prise": prise,
        "km": km,
        "passages": passages,
        "n_passages": n_passages,
        "n_collecte": n_collecte,
        "n_photo": n_photo,
        "part_photo": round(100 * n_photo / n_collecte, 1) if n_collecte else 0,
        "vidages": VidageDecharge.objects.filter(tournee=tournee).count(),
        "pleins": pleins,
        "incidents_absent": incidents_absent,
    }
    return render(request, "tournees/live.html", ctx)


def _ligne_decision(dec: DecisionAbsence) -> dict:
    return {"d": dec, "collecte": dec.passage.collecte, "domicile": dec.passage.collecte.domicile}


def decisions_liste(request):
    en_attente = restreindre(
        DecisionAbsence.objects.filter(decide_le__isnull=True)
        .select_related("passage__collecte__domicile__client")
        .order_by("cree_le"),
        acteur_courant(request),
        chemin="passage__collecte__domicile__client__ville",
    )
    lignes = [_ligne_decision(d) for d in en_attente]
    return render(request, "decisions/liste.html", {"lignes": lignes, "total": len(lignes)})


@require_POST
def decision_trancher(request, pk):
    decision = get_object_or_404(
        DecisionAbsence.objects.select_related("passage__collecte__domicile__client"), pk=pk
    )
    assert_meme_ville(
        acteur_courant(request), decision, chemin="passage.collecte.domicile.client.ville"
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


def passage_photo(request, pk):
    """Photo de preuve d'un passage — cloisonnée à la ville du gérant."""
    from django.core.files.storage import default_storage
    from django.http import FileResponse, Http404

    from apps.collectes.models import Passage

    passage = get_object_or_404(Passage.objects.select_related("collecte__domicile__client"), pk=pk)
    assert_meme_ville(acteur_courant(request), passage, chemin="collecte.domicile.client.ville")
    if not passage.photo.startswith("photos/") or not default_storage.exists(passage.photo):
        raise Http404("Photo absente.")
    return FileResponse(
        default_storage.open(passage.photo, "rb"), content_type="image/jpeg",
        headers={"Cache-Control": "private, no-store"},
    )
