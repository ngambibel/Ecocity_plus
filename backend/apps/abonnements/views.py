"""Écrans back-office des abonnements : recherche + suivi des relances / reconquête (§7.6)."""

from __future__ import annotations

from django.db.models import Count, Q
from django.shortcuts import render

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.abonnements.selectors import suivi_relance
from apps.clients.models import Domicile, StatutCycleVie
from apps.comptes.acces import restreindre, ville_de
from apps.core.backoffice import acteur_courant

#: Classe CSS de chip par statut d'abonnement (thème eco.css).
_CHIP_ABO = {
    StatutAbonnement.ACTIF: "ok",
    StatutAbonnement.EXPIRE: "warn",
    StatutAbonnement.ANNULE: "mute nd",
}


def recherche_abonnements(request):
    """Barre de recherche du dashboard : abonnements des clients par nom ou téléphone.

    Cloisonné à la ville du gérant (administrateur global = toutes les villes). La recherche
    porte sur le nom et le téléphone du client ; vide, la page invite à saisir un terme.
    """
    acteur = acteur_courant(request)
    q = (request.GET.get("q") or "").strip()
    resultats = []
    total = 0
    if q:
        qs = restreindre(
            Abonnement.objects.select_related("client", "domicile__zone").order_by("-cree_le"),
            acteur,
            chemin="client__ville",
        ).filter(Q(client__nom__icontains=q) | Q(client__telephone__icontains=q))
        total = qs.count()
        for abo in qs[:100]:
            resultats.append({
                "abo": abo,
                "statut_label": StatutAbonnement(abo.statut).label,
                "chip": _CHIP_ABO.get(abo.statut, "mute"),
            })
    contexte = {"q": q, "resultats": resultats, "total": total}
    # Recherche instantanée (HTMX) : on ne renvoie que la zone des résultats pendant la frappe.
    if request.headers.get("HX-Request"):
        return render(request, "abonnements/_resultats_recherche.html", contexte)
    return render(request, "abonnements/recherche.html", contexte)


def relances_liste(request):
    acteur = acteur_courant(request)
    ville = ville_de(acteur)
    suivi = suivi_relance(ville=ville)
    a_relancer = suivi["a_relancer"]
    a_reconquerir = suivi["a_reconquerir"]

    # Entonnoir du cycle de vie (J-5/J-2/J0 depuis le sélecteur ; grâce/suspendus/résiliés par statut).
    def _bucket(bas, haut):
        return sum(1 for x in a_relancer if bas <= x["jours"] <= haut)

    domiciles_ville = restreindre(Domicile.objects, acteur, chemin="client__ville")
    statuts = {
        row["statut"]: row["n"]
        for row in domiciles_ville.values("statut").annotate(n=Count("id"))
    }
    funnel = [
        {"cle": "J-5", "n": _bucket(3, 5), "sous": "1er rappel", "cls": "amb"},
        {"cle": "J-2", "n": _bucket(1, 2), "sous": "lien direct", "cls": "amb"},
        {"cle": "J0", "n": _bucket(0, 0), "sous": "dernier rappel", "cls": "or"},
        {"cle": "Grâce", "n": statuts.get(StatutCycleVie.EN_GRACE, 0), "sous": "J+1 → J+3", "cls": "amb"},
        {"cle": "Suspendus", "n": statuts.get(StatutCycleVie.SUSPENDU, 0), "sous": "à relancer", "cls": "rose"},
        {"cle": "Résiliés", "n": statuts.get(StatutCycleVie.RESILIE, 0), "sous": "J+30", "cls": "mute"},
    ]

    # Prospects (ouverture de zone).
    prospects = statuts.get(StatutCycleVie.PROSPECT, 0)

    # Taux de renouvellement (domiciles avec ≥ 2 abonnements).
    doms_abonnes = domiciles_ville.filter(abonnements__isnull=False).distinct().count()
    doms_renouv = domiciles_ville.annotate(na=Count("abonnements")).filter(na__gte=2).count()

    return render(request, "abonnements/relances.html", {
        "funnel": funnel,
        "a_relancer": a_relancer,
        "a_reconquerir": a_reconquerir,
        "n_relancer": len(a_relancer),
        "n_reconquerir": len(a_reconquerir),
        "prospects": prospects,
        "renouvellement": round(100 * doms_renouv / doms_abonnes) if doms_abonnes else 0,
    })
