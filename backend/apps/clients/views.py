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
from apps.comptes.acces import acces_global, assert_meme_ville, restreindre
from apps.core.backoffice import acteur_courant, adresse_ip
from apps.core.exceptions import ErreurMetier
from apps.tarification.services import fiche_en_vigueur, proposer_tarif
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
    acteur = acteur_courant(request)
    clients = restreindre(
        Client.objects.prefetch_related("domiciles__zone")
        .annotate(nb_domiciles=Count("domiciles"))
        .order_by("nom"),
        acteur,
        chemin="ville",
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
        "nb_domiciles": restreindre(Domicile.objects, acteur, chemin="client__ville").count(),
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
    assert_meme_ville(acteur_courant(request), client, chemin="ville")
    from apps.abonnements.models import Abonnement, StatutAbonnement
    from apps.core.dates import aujourdhui
    from apps.paiements.models import Paiement
    from apps.planification.models import CollectePlanifiee, StatutCollecte

    auj = aujourdhui()
    domiciles = []
    for dom in client.domiciles.all():
        abo = next(
            (a for a in Abonnement.objects.filter(domicile=dom, statut=StatutAbonnement.ACTIF)
             .order_by("periode") if a.fin > auj),
            None,
        )
        abo_pct, abo_faites, abo_total = 0, 0, 0
        if abo:
            cs = list(CollectePlanifiee.objects.filter(abonnement=abo))
            abo_total = len(cs)
            abo_faites = sum(1 for c in cs if c.statut == StatutCollecte.EFFECTUEE)
            abo_pct = round(100 * abo_faites / abo_total) if abo_total else 0
        collectes = list(
            CollectePlanifiee.objects.filter(domicile=dom, date_effective__gte=auj)
            .order_by("date_effective")[:6]
        )
        domiciles.append({
            "dom": dom,
            "statut_label": StatutCycleVie(dom.statut).label,
            "chip": CHIP_STATUT.get(dom.statut, "mute"),
            "tarif": fiche_en_vigueur(dom),
            "fiches": dom.fiches_tarifaires.order_by("-cree_le")[:4],
            "qr": dom.qr_codes.exclude(statut=StatutQr.DESACTIVE).first(),
            "abo": abo, "abo_pct": abo_pct, "abo_faites": abo_faites, "abo_total": abo_total,
            "collectes": collectes,
        })
    paiements = list(
        Paiement.objects.filter(client=client).order_by("-cree_le")[:5]
    )
    ctx = {
        "client": client,
        "statut_global": client.statut_global,
        "statut_global_label": StatutCycleVie(client.statut_global).label,
        "chip_global": CHIP_STATUT.get(client.statut_global, "mute"),
        "domiciles": domiciles,
        "paiements": paiements,
    }
    return render(request, "clients/fiche.html", ctx)


@require_POST
def tarif_proposer(request):
    """Fixe/négocie le tarif mensuel **propre à un client** (par domicile), depuis sa fiche.

    Au-dessus du plancher de zone : validé d'emblée ; en dessous (ou hors zone) : part en
    validation chez l'administrateur (règle existante de `proposer_tarif`). C'est le levier
    pour que le prix d'abonnement varie d'un client à l'autre.
    """
    acteur = acteur_courant(request)
    domicile = get_object_or_404(
        Domicile.objects.select_related("client", "zone"), pk=request.POST.get("domicile_id")
    )
    assert_meme_ville(acteur, domicile, chemin="client.ville")
    try:
        montant = int(request.POST.get("montant_mensuel") or 0)
        remise = int(request.POST.get("remise_pct") or 0)
    except (TypeError, ValueError):
        messages.error(request, "Montant ou remise invalide.")
        return redirect("clients:fiche", pk=domicile.client_id)
    try:
        fiche = proposer_tarif(
            domicile=domicile, montant_mensuel=montant, auteur=acteur,
            remise_pct=remise, motif=(request.POST.get("motif") or "").strip(),
            adresse_ip=adresse_ip(request),
        )
    except ErreurMetier as exc:
        messages.error(request, exc.message)
    else:
        if fiche.statut == "validee":
            messages.success(request, f"Tarif fixé à {montant} FCFA/mois (validé).")
        else:
            messages.success(request, f"Tarif à {montant} FCFA/mois proposé — en attente de validation administrateur.")
    return redirect("clients:fiche", pk=domicile.client_id)


def qrcodes_liste(request):
    from django.db.models import Q

    acteur = acteur_courant(request)
    qs = QrCode.objects.select_related("domicile__client").order_by("-cree_le")
    base = QrCode.objects.all()
    if not acces_global(acteur):
        # Les QR libres sont un stock partagé ; les QR attribués ne sont visibles que si le
        # domicile appartient à la ville de l'acteur.
        v = getattr(acteur, "ville", None)
        filtre = Q(domicile__isnull=True) | Q(domicile__client__ville=v) if v is not None else Q(pk__in=[])
        qs = qs.filter(filtre)
        base = base.filter(filtre)
    compte = {s.value: base.filter(statut=s).count() for s in StatutQr}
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
    qr = get_object_or_404(QrCode.objects.select_related("domicile__client"), pk=pk)
    if qr.domicile_id:  # les QR libres sont un stock partagé entre villes
        assert_meme_ville(acteur_courant(request), qr, chemin="domicile.client.ville")
    desactiver_qr(qr)
    return redirect("clients:qrcodes")


def domicile_qr_pdf(request, pk):
    """PDF du QR d'un domicile (fiche à imprimer/remettre au client)."""
    from django.http import HttpResponse

    from apps.clients.qrpdf import pdf_qr_domicile

    domicile = get_object_or_404(Domicile.objects.select_related("client", "zone"), pk=pk)
    assert_meme_ville(acteur_courant(request), domicile, chemin="client.ville")
    pdf = pdf_qr_domicile(domicile)
    reponse = HttpResponse(pdf, content_type="application/pdf")
    reponse["Content-Disposition"] = f'inline; filename="qr-{domicile.pk}.pdf"'
    return reponse


def zone_qr_pdf(request, pk):
    """Planche PDF de tous les QR des domiciles d'une zone (9 par page)."""
    from django.http import HttpResponse

    from apps.clients.qrpdf import pdf_qr_zone
    from apps.zones.models import Zone

    zone = get_object_or_404(Zone, pk=pk)
    assert_meme_ville(acteur_courant(request), zone, chemin="ville")
    domiciles = (
        Domicile.objects.filter(zone=zone)
        .select_related("client", "zone")
        .order_by("client__nom")
    )
    pdf = pdf_qr_zone(zone, domiciles)
    reponse = HttpResponse(pdf, content_type="application/pdf")
    reponse["Content-Disposition"] = f'inline; filename="qr-zone-{zone.code}.pdf"'
    return reponse


def inscription(request):
    """Page publique « Je veux m'abonner » : crée un prospect (client + domicile Prospect).

    Position approximative (épingle/‎géoloc du navigateur) ; un agent confirmera sur place.
    """
    from django.contrib.gis.geos import Point
    from django.core.exceptions import ValidationError

    from apps.clients.models import Volume
    from apps.clients.services import inscrire_prospect
    from apps.core.exceptions import ErreurMetier

    contexte = {"volumes": Volume.choices, "donnees": {}}
    if request.method == "POST":
        d = request.POST
        contexte["donnees"] = d
        try:
            lat = float(d.get("lat") or 4.05)
            lng = float(d.get("lng") or 9.70)
            dom = inscrire_prospect(
                nom=(d.get("nom") or "").strip(),
                telephone=(d.get("telephone") or "").strip(),
                email=(d.get("email") or "").strip(),
                position=Point(lng, lat),
                repere=(d.get("repere") or "").strip(),
                nb_personnes=int(d.get("nb_personnes") or 1),
                volume=(d.get("volume") or Volume.MOYEN),
            )
            contexte["succes"] = {
                "client": dom.client.nom,
                "zone": dom.zone.code if dom.zone_id else None,
                "hors_zone": dom.zone_id is None,
            }
        except (ErreurMetier, ValidationError, ValueError) as exc:
            contexte["erreur"] = getattr(exc, "message", None) or "Vérifiez vos informations (nom, téléphone au format +237…)."
    return render(request, "public/rejoindre.html", contexte)


def absences_liste(request):
    """Back-office : signalements d'absence à traiter + absences appliquées (§9)."""
    from apps.clients.models import Absence

    acteur = acteur_courant(request)
    a_traiter = restreindre(
        Absence.objects.filter(confirmee=False, annulee=False)
        .select_related("domicile__client", "saisie_par")
        .order_by("debut"),
        acteur,
        chemin="domicile__client__ville",
    )
    appliquees = restreindre(
        Absence.objects.filter(confirmee=True, annulee=False)
        .select_related("domicile__client")
        .order_by("-debut"),
        acteur,
        chemin="domicile__client__ville",
    )[:50]
    return render(request, "clients/absences.html", {
        "a_traiter": a_traiter, "n_traiter": a_traiter.count(), "appliquees": appliquees,
    })


@require_POST
def absence_appliquer(request, pk):
    """Confirme et applique un signalement d'absence (retire les collectes de la période)."""
    from apps.clients.models import Absence
    from apps.core.backoffice import acteur_courant, adresse_ip
    from apps.core.exceptions import ErreurMetier
    from apps.planification.services import appliquer_absence

    absence = get_object_or_404(Absence, pk=pk)
    assert_meme_ville(acteur_courant(request), absence, chemin="domicile.client.ville")
    try:
        appliquer_absence(absence, acteur=acteur_courant(request), adresse_ip=adresse_ip(request))
        absence.confirmee = True
        absence.save(update_fields=["confirmee", "modifie_le"])
        messages.success(request, "Absence appliquée.")
    except ErreurMetier as exc:
        messages.error(request, exc.message)
    return redirect("clients:absences")


@require_POST
def absence_annuler(request, pk):
    """Annule une absence : restaure les collectes et le statut."""
    from apps.clients.models import Absence
    from apps.core.backoffice import acteur_courant, adresse_ip
    from apps.core.exceptions import ErreurMetier
    from apps.planification.services import annuler_absence

    absence = get_object_or_404(Absence, pk=pk)
    assert_meme_ville(acteur_courant(request), absence, chemin="domicile.client.ville")
    try:
        annuler_absence(absence, acteur=acteur_courant(request), adresse_ip=adresse_ip(request))
        messages.success(request, "Absence annulée.")
    except ErreurMetier as exc:
        messages.error(request, exc.message)
    return redirect("clients:absences")
