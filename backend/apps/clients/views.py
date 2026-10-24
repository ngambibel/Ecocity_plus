"""Écrans back-office des clients, domiciles et QR codes (Voie A : templates + HTMX).

Les vues ne portent aucune règle métier : elles lisent via les modèles/selectors et
délèguent toute action aux services. L'authentification par rôle sera branchée avec
l'écran Connexion (sous-étape auth) ; en l'état les écrans servent au test de rendu.
"""

from __future__ import annotations

from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.clients.models import Client, Domicile, QrCode, StatutCycleVie, StatutQr
from apps.clients.services import desactiver_qr, generer_qr
from apps.tarification.services import fiche_en_vigueur
from apps.zones.views import _libelle_jours

#: Classe CSS de chip par statut de domicile (thème eco.css).
CHIP_STATUT = {
    StatutCycleVie.ACTIF: "ok",
    StatutCycleVie.EN_GRACE: "warn",
    StatutCycleVie.SUSPENDU: "bad",
    StatutCycleVie.ABSENT: "vio",
    StatutCycleVie.PROSPECT: "mute",
    StatutCycleVie.RESILIE: "mute nd",
}


def clients_liste(request):
    clients = (
        Client.objects.prefetch_related("domiciles__zone")
        .annotate(nb_domiciles=Count("domiciles"))
        .order_by("nom")
    )
    # Répartition par statut (compteurs d'en-tête).
    repartition = {s.value: 0 for s in StatutCycleVie}
    lignes = []
    for client in clients:
        statut = client.statut_global
        repartition[statut] += 1
        premier = client.domiciles.first()
        lignes.append(
            {
                "client": client,
                "nb_domiciles": client.nb_domiciles,
                "statut": statut,
                "statut_label": StatutCycleVie(statut).label,
                "chip": CHIP_STATUT.get(statut, "mute"),
                "zone": premier.zone if premier else None,
                "zone_jours": _libelle_jours(premier.zone.jours) if premier and premier.zone_id else "",
                "tarif": fiche_en_vigueur(premier) if premier else None,
            }
        )
    ctx = {
        "lignes": lignes,
        "total": len(lignes),
        "nb_domiciles": Domicile.objects.count(),
        "repartition": [
            {"statut": s, "label": StatutCycleVie(s).label, "chip": CHIP_STATUT[s], "n": repartition[s]}
            for s in StatutCycleVie.values
        ],
    }
    return render(request, "clients/liste.html", ctx)


def client_fiche(request, pk):
    client = get_object_or_404(
        Client.objects.prefetch_related("domiciles__zone", "domiciles__qr_codes", "domiciles__fiches_tarifaires"),
        pk=pk,
    )
    domiciles = []
    for dom in client.domiciles.all():
        domiciles.append(
            {
                "dom": dom,
                "statut_label": StatutCycleVie(dom.statut).label,
                "chip": CHIP_STATUT.get(dom.statut, "mute"),
                "tarif": fiche_en_vigueur(dom),
                "qr": dom.qr_codes.exclude(statut=StatutQr.DESACTIVE).first(),
            }
        )
    ctx = {
        "client": client,
        "statut_global": client.statut_global,
        "statut_global_label": StatutCycleVie(client.statut_global).label,
        "chip_global": CHIP_STATUT.get(client.statut_global, "mute"),
        "domiciles": domiciles,
    }
    return render(request, "clients/fiche.html", ctx)


def qrcodes_liste(request):
    qs = QrCode.objects.select_related("domicile__client").order_by("-cree_le")
    compte = {s.value: QrCode.objects.filter(statut=s).count() for s in StatutQr}
    ctx = {
        "qr_codes": qs[:200],
        "total": qs.count(),
        "compte": compte,
    }
    return render(request, "clients/qrcodes.html", ctx)


@require_POST
def qr_generer_lot(request):
    """Génère un lot de QR libres (stock d'autocollants à imprimer)."""
    try:
        n = min(max(int(request.POST.get("n", 10)), 1), 500)
    except (TypeError, ValueError):
        n = 10
    for _ in range(n):
        generer_qr()
    messages.success(request, f"{n} QR codes générés.")
    return redirect("clients:qrcodes")


@require_POST
def qr_desactiver(request, pk):
    """Désactive un QR (abîmé/perdu) : il sera refusé au scan."""
    desactiver_qr(get_object_or_404(QrCode, pk=pk))
    return redirect("clients:qrcodes")
