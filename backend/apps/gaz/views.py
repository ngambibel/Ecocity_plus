"""Écrans back-office gaz (gérants) : dépôts partenaires, stock, supervision des commandes.

Cloisonnés par ville (`restreindre` / `assert_meme_ville`) et protégés par le middleware
back-office (`ExigerConnexionBackOffice` → administrateur / superviseur). Les vues valident
l'entrée et appellent les services ; aucune règle métier ici.
"""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.comptes.acces import acces_global, assert_meme_ville, restreindre, ville_de
from apps.comptes.services import creer_livreur
from apps.core.backoffice import acteur_courant, adresse_ip
from apps.core.exceptions import ErreurMetier
from apps.gaz import services
from apps.gaz.models import (
    CommandeGaz,
    DepotPartenaire,
    FormatBouteille,
    MouvementStock,
    StatutCommande,
    StockBouteille,
)
from apps.zones.models import Ville


def _villes_pour(acteur):
    if acces_global(acteur):
        return list(Ville.objects.order_by("nom"))
    ville = ville_de(acteur)
    return [ville] if ville is not None else []


def _ville_choisie(request, acteur):
    if not acces_global(acteur):
        return ville_de(acteur)
    vid = request.POST.get("ville") or request.GET.get("ville")
    return Ville.objects.filter(pk=vid).first() if vid else None


def depots_liste(request):
    acteur = acteur_courant(request)
    depots = list(
        restreindre(
            DepotPartenaire.objects.select_related("ville").prefetch_related("stocks"),
            acteur, chemin="ville",
        ).order_by("nom")
    )
    return render(request, "gaz/depots.html", {"depots": depots})


@require_http_methods(["GET", "POST"])
def depot_nouveau(request):
    acteur = acteur_courant(request)
    villes = _villes_pour(acteur)
    d = {"nom": "", "telephone": "", "adresse": "", "lat": "", "lng": "", "ville": "",
         "frais_livraison": "0"}
    if request.method == "POST":
        d |= {k: (request.POST.get(k) or "").strip() for k in d}
        ville = _ville_choisie(request, acteur)
        try:
            if ville is None:
                raise ErreurMetier("Choisis une ville.")
            depot = services.creer_depot(
                ville=ville, nom=d["nom"], lat=d["lat"], lng=d["lng"],
                telephone=d["telephone"], adresse=d["adresse"],
                frais_livraison=d["frais_livraison"] or 0, acteur=acteur,
            )
        except (ErreurMetier, ValueError) as exc:
            messages.error(request, getattr(exc, "message", None) or str(exc))
        else:
            messages.success(request, f"Dépôt {depot.nom} enregistré.")
            return redirect("gaz_web:depot-detail", pk=depot.pk)
    return render(request, "gaz/depot_nouveau.html", {
        "d": d, "villes": villes, "multi_villes": acces_global(acteur),
    })


def depot_detail(request, pk):
    acteur = acteur_courant(request)
    depot = get_object_or_404(DepotPartenaire.objects.select_related("ville"), pk=pk)
    assert_meme_ville(acteur, depot, chemin="ville")
    stocks = list(depot.stocks.order_by("format"))
    formats_restants = [
        f for f in FormatBouteille.choices if f[0] not in {s.format for s in stocks}
    ]
    mouvements = list(
        MouvementStock.objects.filter(stock__depot=depot)
        .select_related("stock", "par")
        .order_by("-cree_le")[:20]
    )
    return render(request, "gaz/depot_detail.html", {
        "depot": depot, "stocks": stocks, "formats_restants": formats_restants,
        "mouvements": mouvements,
    })


@require_POST
def stock_ajouter(request, pk):
    acteur = acteur_courant(request)
    depot = get_object_or_404(DepotPartenaire, pk=pk)
    assert_meme_ville(acteur, depot, chemin="ville")
    try:
        services.creer_stock(
            depot=depot,
            format=request.POST.get("format"),
            quantite=int(request.POST.get("quantite") or 0),
            prix_unitaire=int(request.POST.get("prix_unitaire") or 0),
        )
        messages.success(request, "Ligne de stock créée.")
    except (ErreurMetier, ValueError) as exc:
        messages.error(request, getattr(exc, "message", None) or str(exc))
    return redirect("gaz_web:depot-detail", pk=depot.pk)


@require_POST
def stock_mouvement(request, pk):
    """Entrée (réassort) ou inventaire sur une ligne de stock."""
    acteur = acteur_courant(request)
    stock = get_object_or_404(StockBouteille.objects.select_related("depot"), pk=pk)
    assert_meme_ville(acteur, stock, chemin="depot.ville")
    action = request.POST.get("action")
    try:
        if action == "entree":
            services.mouvement_entree(
                stock=stock, quantite=int(request.POST.get("quantite") or 0),
                par=acteur, motif=(request.POST.get("motif") or "").strip(),
            )
            messages.success(request, "Entrée enregistrée.")
        elif action == "inventaire":
            services.ajuster_inventaire(
                stock=stock, nouvelle_quantite=int(request.POST.get("quantite") or 0),
                par=acteur, motif=(request.POST.get("motif") or "").strip(),
            )
            messages.success(request, "Inventaire enregistré.")
        else:
            messages.error(request, "Action inconnue.")
    except (ErreurMetier, ValueError) as exc:
        messages.error(request, getattr(exc, "message", None) or str(exc))
    return redirect("gaz_web:depot-detail", pk=stock.depot_id)


def commandes_liste(request):
    acteur = acteur_courant(request)
    commandes = list(
        restreindre(
            CommandeGaz.objects.select_related("client", "domicile", "depot", "livreur", "paiement"),
            acteur, chemin="client__ville",
        ).order_by("-cree_le")[:100]
    )
    stats = {s.value: 0 for s in StatutCommande}
    for c in commandes:
        stats[c.statut] = stats.get(c.statut, 0) + 1
    return render(request, "gaz/commandes.html", {"commandes": commandes, "stats": stats})


@require_http_methods(["GET", "POST"])
def livreur_nouveau(request):
    acteur = acteur_courant(request)
    villes = _villes_pour(acteur)
    d = {"nom": "", "telephone": "", "ville": ""}
    if request.method == "POST":
        d |= {k: (request.POST.get(k) or "").strip() for k in d}
        mot_de_passe = request.POST.get("mot_de_passe") or ""
        ville = _ville_choisie(request, acteur)
        try:
            if ville is None:
                raise ErreurMetier("Choisis une ville.")
            livreur = creer_livreur(
                ville=ville, telephone=d["telephone"], nom=d["nom"],
                mot_de_passe=mot_de_passe, acteur=acteur, adresse_ip=adresse_ip(request),
            )
        except (ErreurMetier, ValueError) as exc:
            messages.error(request, getattr(exc, "message", None) or str(exc))
        else:
            messages.success(request, f"Livreur {livreur.nom or livreur.telephone} créé.")
            return redirect("gaz_web:commandes")
    return render(request, "gaz/livreur_nouveau.html", {
        "d": d, "villes": villes, "multi_villes": acces_global(acteur),
    })
