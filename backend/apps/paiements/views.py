"""Écran back-office des paiements (Voie A : templates + HTMX).

Le superviseur encaisse un paiement **espèces** pour un domicile : l'action appelle le
service (aucune règle métier dans la vue), affiche le **reçu numéroté** et rafraîchit la
liste. Le reçu imprimable est accessible par son URL.
"""

from __future__ import annotations

from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.clients.models import Domicile, StatutCycleVie
from apps.comptes.acces import assert_meme_ville, restreindre
from apps.core.backoffice import acteur_courant, adresse_ip
from apps.core.exceptions import ErreurMetier
from apps.paiements.models import (
    MoyenPaiement,
    Operateur,
    Paiement,
    StatutPaiement,
)
from apps.paiements.services import encaisser_especes

#: Durées proposées (mois) — alignées sur DureeMois des abonnements.
_DUREES = [1, 3, 6]


def _domiciles_encaissables(acteur=None):
    """Domiciles auxquels on peut vendre un abonnement (hors résiliés), ville de l'acteur."""
    return restreindre(
        Domicile.objects.exclude(statut=StatutCycleVie.RESILIE)
        .select_related("client", "zone")
        .order_by("client__nom", "repere"),
        acteur,
        chemin="client__ville",
    )


def _filtrer(request):
    """Applique les filtres GET (moyen, statut, opérateur, recherche) à la liste."""
    qs = restreindre(
        Paiement.objects.select_related("client", "domicile", "encaisse_par").order_by("-cree_le"),
        acteur_courant(request),
        chemin="client__ville",
    )
    f = {
        "moyen": request.GET.get("moyen", ""),
        "statut": request.GET.get("statut", ""),
        "operateur": request.GET.get("operateur", ""),
        "q": request.GET.get("q", "").strip(),
    }
    if f["moyen"]:
        qs = qs.filter(moyen=f["moyen"])
    if f["statut"]:
        qs = qs.filter(statut=f["statut"])
    if f["operateur"]:
        qs = qs.filter(operateur=f["operateur"])
    if f["q"]:
        qs = qs.filter(
            Q(client__nom__icontains=f["q"])
            | Q(reference_interne__icontains=f["q"])
            | Q(reference__icontains=f["q"])
            | Q(numero_recu__icontains=f["q"])
        )
    return qs, f


def _soldes_par_moyen(acteur=None):
    """Totaux encaissés (confirmés) par opérateur Mobile Money et en espèces (ville de l'acteur)."""
    confirmes = restreindre(
        Paiement.objects.filter(statut=StatutPaiement.CONFIRME), acteur, chemin="client__ville"
    )
    par_operateur = {
        row["operateur"]: {"total": row["total"], "nombre": row["nombre"]}
        for row in confirmes.filter(moyen=MoyenPaiement.MOBILE_MONEY)
        .values("operateur")
        .annotate(total=Sum("montant"), nombre=Count("id"))
    }
    especes = confirmes.filter(moyen=MoyenPaiement.ESPECES).aggregate(
        total=Sum("montant"), nombre=Count("id")
    )
    lignes = []
    for code, libelle in Operateur.choices:
        data = par_operateur.get(code, {"total": 0, "nombre": 0})
        lignes.append({"libelle": libelle, "total": data["total"] or 0, "nombre": data["nombre"]})
    lignes.append({"libelle": "Espèces", "total": especes["total"] or 0, "nombre": especes["nombre"]})
    return lignes


def paiements_liste(request):
    from apps.core.dates import aujourdhui
    from apps.paiements.models import EvenementWebhook

    acteur = acteur_courant(request)
    qs, filtres = _filtrer(request)
    paiements = list(qs[:200])
    soldes = _soldes_par_moyen(acteur)

    auj = aujourdhui()
    confirmes_mois = restreindre(
        Paiement.objects.filter(
            statut=StatutPaiement.CONFIRME, cree_le__year=auj.year, cree_le__month=auj.month
        ),
        acteur,
        chemin="client__ville",
    )
    encaisse = confirmes_mois.aggregate(t=Sum("montant"), n=Count("id"))
    especes_mois = confirmes_mois.filter(moyen=MoyenPaiement.ESPECES).aggregate(t=Sum("montant"), n=Count("id"))
    en_attente = restreindre(
        Paiement.objects.filter(moyen=MoyenPaiement.MOBILE_MONEY, statut=StatutPaiement.EN_ATTENTE),
        acteur,
        chemin="client__ville",
    ).count()
    ecarts_qs = restreindre(
        EvenementWebhook.objects.filter(resultat="ecart_montant").select_related("paiement__client"),
        acteur,
        chemin="paiement__client__ville",
    )
    n_examiner = ecarts_qs.count()

    # Donut : répartition des paiements confirmés par moyen/opérateur.
    total_n = sum(s["nombre"] for s in soldes) or 1
    donut = []
    cumul = 0.0
    couleurs = {"MTN Mobile Money": "#FFB547", "Orange Money": "#F26A1B", "Espèces": "#5A5058"}
    for s in soldes:
        part = 100 * s["nombre"] / total_n
        donut.append({
            "libelle": s["libelle"], "pct": round(part, 1),
            "couleur": couleurs.get(s["libelle"], "#38D6FF"),
            "debut": round(cumul, 2), "fin": round(cumul + part, 2),
        })
        cumul += part
    donut_gradient = ", ".join(f"{d['couleur']} {d['debut']}% {d['fin']}%" for d in donut) or "#5A5058 0 100%"
    solde_campay = sum(s["total"] for s in soldes if s["libelle"] != "Espèces")

    ctx = {
        "paiements": paiements,
        "total": len(paiements),
        "domiciles": _domiciles_encaissables(acteur),
        "durees": _DUREES,
        "filtres": filtres,
        "soldes": soldes,
        "moyens": MoyenPaiement.choices,
        "statuts": StatutPaiement.choices,
        "operateurs": Operateur.choices,
        "encaisse_total": encaisse["t"] or 0,
        "encaisse_n": encaisse["n"] or 0,
        "encaisse_m": f"{(encaisse['t'] or 0) / 1_000_000:.2f}".replace(".", ","),
        "en_attente": en_attente,
        "n_examiner": n_examiner,
        "especes_total": especes_mois["t"] or 0,
        "especes_n": especes_mois["n"] or 0,
        "donut": donut,
        "donut_gradient": donut_gradient,
        "donut_total": total_n if soldes else 0,
        "solde_campay": solde_campay,
        "ecart": ecarts_qs.first(),
    }
    return render(request, "paiements/liste.html", ctx)


def ecarts(request):
    """Rapport des écarts de rapprochement (statut local ↔ fournisseur) pour une date."""
    import datetime as dt

    from apps.comptes.acces import ville_de
    from apps.core.dates import aujourdhui
    from apps.paiements.services import ecarts_du_jour

    param = request.GET.get("jour")
    try:
        jour = dt.date.fromisoformat(param) if param else aujourdhui()
    except ValueError:
        jour = aujourdhui()
    lignes = ecarts_du_jour(jour, ville=ville_de(acteur_courant(request)))
    return render(request, "paiements/ecarts.html", {"ecarts": lignes, "jour": jour, "total": len(lignes)})


def paiement_detail(request, pk):
    paiement = get_object_or_404(
        Paiement.objects.select_related("client", "domicile__zone", "encaisse_par", "abonnement"),
        pk=pk,
    )
    assert_meme_ville(acteur_courant(request), paiement, chemin="client.ville")
    evenements = paiement.evenements.order_by("-cree_le")
    return render(request, "paiements/detail.html", {"p": paiement, "evenements": evenements})


@require_POST
def encaisser(request):
    domicile_id = request.POST.get("domicile") or ""
    try:
        duree = int(request.POST.get("duree_mois") or 1)
    except (TypeError, ValueError):
        duree = 1
    domicile = get_object_or_404(Domicile.objects.select_related("client"), pk=domicile_id)
    assert_meme_ville(acteur_courant(request), domicile, chemin="client.ville")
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


def finances(request):
    """Finances de la ville : registre interne, **solde CamPay réel**, retraits, et retrait sécurisé.

    Un gérant (superviseur) voit **sa** ville et peut lancer un retrait ; l'administrateur global
    voit le registre de **toutes** les villes (lecture seule, sans formulaire de retrait).
    """
    from apps.comptes.acces import acces_global, ville_de
    from apps.paiements.finances import (
        secondes_avant_deverrouillage,
        solde_campay_global,
        solde_ville,
    )
    from apps.paiements.models import Retrait

    acteur = acteur_courant(request)
    ville = ville_de(acteur)
    # Le **solde CamPay global** (compte unique, toutes villes) n'est visible que des
    # administrateurs ; un gérant de ville ne voit que le registre de sa ville.
    peut_voir_campay = acces_global(acteur)

    registre = solde_ville(ville) if ville is not None else None
    registres_villes = None
    if ville is None:  # administrateur global : vue d'ensemble par ville
        from apps.zones.models import Ville

        registres_villes = [
            {"ville": v, **solde_ville(v)}
            for v in Ville.objects.filter(actif=True).order_by("code")
        ]

    campay = solde_campay_global() if peut_voir_campay else None
    retraits = list(
        restreindre(
            Retrait.objects.select_related("ville", "demande_par").order_by("-cree_le"),
            acteur,
            chemin="ville",
        )[:100]
    )

    a_2fa = False
    if acteur is not None:
        from django_otp.plugins.otp_totp.models import TOTPDevice

        a_2fa = TOTPDevice.objects.filter(user=acteur, confirmed=True).exists()

    reste = secondes_avant_deverrouillage(acteur) if acteur is not None else 0
    ctx = {
        "ville": ville,
        "registre": registre,
        "registres_villes": registres_villes,
        "campay": campay,
        "peut_voir_campay": peut_voir_campay,
        "retraits": retraits,
        "total": len(retraits),
        "operateurs": Operateur.choices,
        "a_2fa": a_2fa,
        "verrou_minutes": (reste // 60 + 1) if reste > 0 else 0,
        # Le gérant retire pour sa ville ; l'administrateur (sans ville) retire pour une ville
        # qu'il choisit → le formulaire reste visible pour les deux.
        "peut_retirer": ville is not None or peut_voir_campay,
    }
    return render(request, "paiements/finances.html", ctx)


@require_POST
def retrait(request):
    """Lance un retrait pour la ville du gérant (protégé par code Google Authenticator)."""
    from apps.comptes.acces import acces_global
    from apps.paiements.finances import demander_retrait
    from apps.paiements.models import StatutRetrait

    acteur = acteur_courant(request)
    try:
        montant = int((request.POST.get("montant") or "0").strip() or 0)
    except (TypeError, ValueError):
        montant = 0

    # L'administrateur (sans ville) choisit la ville du retrait ; pour un gérant, le POST `ville`
    # est ignoré (le service force sa propre ville — pas de retrait d'une autre ville).
    ville_obj = None
    ville_id = request.POST.get("ville")
    if acces_global(acteur) and ville_id:
        from apps.zones.models import Ville

        ville_obj = Ville.objects.filter(pk=ville_id).first()

    try:
        r = demander_retrait(
            gerant=acteur,
            montant=montant,
            beneficiaire=request.POST.get("beneficiaire") or "",
            code_totp=request.POST.get("code") or "",
            operateur=request.POST.get("operateur") or "",
            ville=ville_obj,
            adresse_ip=adresse_ip(request),
        )
    except ErreurMetier as exc:
        messages.error(request, exc.message)
        return redirect("paiements_web:finances")

    if r.statut == StatutRetrait.EN_ATTENTE and r.reference:
        messages.success(
            request,
            f"Retrait de {r.montant} FCFA lancé vers {r.beneficiaire} "
            f"(réf. {r.reference_interne}). En attente de confirmation de l'opérateur.",
        )
    elif r.statut == StatutRetrait.EN_ATTENTE:
        messages.warning(
            request,
            "Retrait pris en compte mais issue incertaine chez l'opérateur — à vérifier avant "
            "de relancer (ne pas réémettre : l'argent est peut-être déjà parti).",
        )
    else:
        messages.error(request, "Le retrait n'a pas abouti.")
    return redirect("paiements_web:finances")


def recu(request, pk):
    paiement = get_object_or_404(
        Paiement.objects.select_related("client", "domicile__zone", "encaisse_par", "abonnement"),
        pk=pk,
        moyen=MoyenPaiement.ESPECES,
    )
    assert_meme_ville(acteur_courant(request), paiement, chemin="client.ville")
    return render(request, "paiements/recu.html", {"p": paiement})
