"""Écrans back-office des rapports : tableau de bord du jour + rentabilité (§8/§9)."""

from __future__ import annotations

import datetime as dt

from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.collectes.models import DecisionAbsence, Passage, StatutPassage
from apps.comptes.acces import restreindre, ville_de
from apps.core.backoffice import acteur_courant
from apps.core.dates import FUSEAU_DOUALA, aujourdhui
from apps.flotte.models import StatutTricycle, Tricycle
from apps.flotte.services import maintenances_dues
from apps.paiements.models import MoyenPaiement, Operateur, Paiement, StatutPaiement
from apps.planification.models import StatutCollecte, StatutTournee, Tournee
from apps.planification.services import arrets_actifs, capacite_depassee
from apps.rapports.models import FaitZoneMois
from apps.tarification.models import FicheTarifaire, StatutFiche

#: Couleurs d'accent cycliques pour les tournées (comme la maquette : orange, cyan, menthe).
_ACCENTS = ["", "cy", "mint"]
_BARRES = ["", "cy"]


def _initiales(user) -> str:
    source = (getattr(user, "nom", "") or getattr(user, "telephone", "") or "?").strip()
    mots = [m for m in source.split() if m]
    if len(mots) >= 2:
        return (mots[0][0] + mots[1][0]).upper()
    return (source[:2]).upper()


def _collectes_par_heure(jour, acteur=None) -> list[dict]:
    """Nombre de collectes validées par heure locale (6 h → 12 h) pour l'histogramme."""
    passages = restreindre(
        Passage.objects.filter(statut=StatutPassage.COLLECTE, recu_le__date=jour),
        acteur,
        chemin="collecte__domicile__client__ville",
    )
    compte: dict[int, int] = {}
    for p in passages:
        h = timezone.localtime(p.recu_le, FUSEAU_DOUALA).hour
        compte[h] = compte.get(h, 0) + 1
    heures = list(range(6, 13))
    maxi = max([compte.get(h, 0) for h in heures] + [1])
    maintenant_h = timezone.localtime(timezone.now(), FUSEAU_DOUALA).hour
    return [
        {
            "label": f"{h:02d}h",
            "pct": round(100 * compte.get(h, 0) / maxi),
            "n": compte.get(h, 0),
            "dim": h > maintenant_h,
        }
        for h in heures
    ]


def tableau_de_bord(request):
    """Tableau de bord du jour — reproduit la maquette EcoCity, câblé aux données live."""
    jour = aujourdhui()
    acteur = acteur_courant(request)
    prenom = (getattr(acteur, "nom", "") or getattr(acteur, "telephone", "") or "").split(" ")[0]

    tournees = list(
        restreindre(
            Tournee.objects.filter(date=jour)
            .select_related("zone", "collecteur", "tricycle")
            .annotate(
                n_total=Count("collectes"),
                n_faites=Count("collectes", filter=Q(collectes__statut=StatutCollecte.EFFECTUEE)),
                n_manquees=Count("collectes", filter=Q(collectes__statut=StatutCollecte.MANQUEE)),
            )
            .order_by("zone__code"),
            acteur,
            chemin="zone__ville",
        )
    )

    cartes_tournee = []
    for i, t in enumerate(tournees):
        en_panne = bool(t.tricycle and t.tricycle.statut == StatutTricycle.EN_PANNE)
        cartes_tournee.append({
            "t": t,
            "pct": round(100 * t.n_faites / t.n_total) if t.n_total else 0,
            "initiales": _initiales(t.collecteur) if t.collecteur else "—",
            "accent": _ACCENTS[i % len(_ACCENTS)],
            "barre": "rose" if en_panne else _BARRES[i % len(_BARRES)],
            "panne": en_panne,
        })

    collectes_total = sum(t.n_total for t in tournees)
    collectes_faites = sum(t.n_faites for t in tournees)
    collectes_manquees = sum(t.n_manquees for t in tournees)
    dus = collectes_faites + collectes_manquees
    pct_jour = round(100 * collectes_faites / collectes_total) if collectes_total else 0
    taux = round(100 * collectes_faites / dus, 1) if dus else 0

    paie_jour = restreindre(
        Paiement.objects.filter(statut=StatutPaiement.CONFIRME, cree_le__date=jour),
        acteur,
        chemin="client__ville",
    ).aggregate(total=Sum("montant"), n=Count("id"))
    mrr = restreindre(
        Abonnement.objects.filter(statut=StatutAbonnement.ACTIF),
        acteur,
        chemin="domicile__client__ville",
    ).aggregate(s=Sum("tarif_mensuel"))["s"] or 0

    # Flux de paiements récents (Mobile Money).
    flux = []
    for p in restreindre(
        Paiement.objects.filter(moyen=MoyenPaiement.MOBILE_MONEY).select_related("client").order_by("-cree_le"),
        acteur,
        chemin="client__ville",
    )[:4]:
        flux.append({
            "p": p,
            "op": "MTN" if p.operateur == Operateur.MTN else "OM",
            "tile": "amb" if p.operateur == Operateur.MTN else "",
            "attente": p.statut == StatutPaiement.EN_ATTENTE,
        })

    # Incidents à traiter.
    decisions_attente = restreindre(
        DecisionAbsence.objects.filter(decide_le__isnull=True),
        acteur,
        chemin="passage__collecte__domicile__client__ville",
    ).count()
    passages_jour = restreindre(
        Passage.objects.filter(recu_le__date=jour), acteur, chemin="collecte__domicile__client__ville"
    )
    suspects = passages_jour.filter(suspect=True).count()
    acces_ko = passages_jour.filter(statut=StatutPassage.ACCES_IMPOSSIBLE).count()
    pannes = list(
        restreindre(
            Tricycle.objects.filter(statut=StatutTricycle.EN_PANNE).select_related("zone"),
            acteur,
            chemin="ville",
        )
    )
    arrets_a_reaffecter = sum(
        arrets_actifs(t) - t.n_faites for t in tournees if t.tricycle and t.tricycle in pannes
    )
    n_incidents = decisions_attente + suspects + acces_ko + len(pannes)

    # Alertes de bas de page.
    capacites = [
        {"t": t, "n": arrets_actifs(t)}
        for t in tournees
        if capacite_depassee(arrets_actifs(t), t.zone.capacite_cible)
    ]
    fiches_sous_plancher = restreindre(
        FicheTarifaire.objects.filter(statut=StatutFiche.EN_ATTENTE),
        acteur,
        chemin="domicile__client__ville",
    ).count()

    ctx = {
        "jour": jour,
        "prenom": prenom or "superviseur",
        "cartes_tournee": cartes_tournee[:3],
        "n_tournees": len(tournees),
        "en_cours": sum(1 for t in tournees if t.statut == StatutTournee.EN_COURS),
        "zones_jours": list(tournees[0].zone.jours) if tournees else [],
        "collectes_faites": collectes_faites,
        "collectes_total": collectes_total,
        "pct_jour": pct_jour,
        "taux": taux,
        "paie_total": paie_jour["total"] or 0,
        "paie_n": paie_jour["n"] or 0,
        "mrr": mrr,
        "mrr_m": f"{mrr / 1_000_000:.2f}".replace(".", ",") if mrr else "0",
        "decisions_attente": decisions_attente,
        "suspects": suspects,
        "acces_ko": acces_ko,
        "pannes": pannes,
        "arrets_a_reaffecter": arrets_a_reaffecter,
        "n_incidents": n_incidents,
        "flux": flux,
        "heures": _collectes_par_heure(jour, acteur),
        "capacites": capacites,
        "fiches_sous_plancher": fiches_sous_plancher,
        "maintenances": maintenances_dues(ville=ville_de(acteur)),
    }
    return render(request, "tableau_de_bord.html", ctx)


def _mois_moins(annee: int, mois: int, k: int) -> tuple[int, int]:
    idx = (annee * 12 + (mois - 1)) - k
    return idx // 12, idx % 12 + 1


def rentabilite(request):
    """Indicateurs de rentabilité par zone (dernier mois complet) — §9, maquette Rentabilité."""
    from apps.clients.models import Domicile
    from apps.rapports.models import FaitTricycleMois
    from apps.rapports.services import zones_marge_negative_deux_mois

    acteur = acteur_courant(request)
    auj = aujourdhui()
    annee, mois = (auj.year - 1, 12) if auj.month == 1 else (auj.year, auj.month - 1)

    doms_ville = restreindre(Domicile.objects, acteur, chemin="client__ville")
    # Domiciles actifs par zone (pour « clients » du tableau).
    doms_par_zone: dict = {}
    for row in doms_ville.values("zone").annotate(n=Count("id")):
        doms_par_zone[row["zone"]] = row["n"]

    faits = restreindre(
        FaitZoneMois.objects.filter(annee=annee, mois=mois).select_related("zone").order_by("-marge"),
        acteur,
        chemin="zone__ville",
    )
    lignes = []
    for f in faits:
        rev = f.revenu or 1
        lignes.append({
            "f": f,
            "clients": doms_par_zone.get(f.zone_id, 0),
            "cout_collecte": round(f.cout_total / f.n_effectuees) if f.n_effectuees else 0,
            "marge_pct": round(100 * f.marge / rev),
        })

    total_rev = sum(x["f"].revenu for x in lignes)
    total_cout = sum(x["f"].cout_total for x in lignes)
    total_marge = sum(x["f"].marge for x in lignes)
    total_eff = sum(x["f"].n_effectuees for x in lignes)

    # Série 6 mois : revenu vs coûts (barres), marge % (ligne).
    serie = []
    maxv = 1
    for k in range(5, -1, -1):
        a, m = _mois_moins(annee, mois, k)
        agg = restreindre(
            FaitZoneMois.objects.filter(annee=a, mois=m), acteur, chemin="zone__ville"
        ).aggregate(r=Sum("revenu"), c=Sum("cout_total"))
        r, c = agg["r"] or 0, agg["c"] or 0
        maxv = max(maxv, r, c)
        serie.append({"label": dt.date(a, m, 1), "rev": r, "cout": c})
    points = []
    for idx, s in enumerate(serie):
        s["h_rev"] = round(100 * s["rev"] / maxv)
        s["h_cout"] = round(100 * s["cout"] / maxv)
        s["marge_pct"] = round(100 * (s["rev"] - s["cout"]) / s["rev"]) if s["rev"] else 0
        x = 50 + idx * 100
        y = round(200 - s["marge_pct"] * 1.9)
        points.append(f"{x} {y}")
    serie_path = "M" + " L".join(points) if points else ""

    # Flotte : coût au km, conso ; anneau = efficience relative (meilleur coût/km = 100 %).
    faits_tri = list(
        restreindre(
            FaitTricycleMois.objects.filter(annee=annee, mois=mois).select_related("tricycle"),
            acteur,
            chemin="tricycle__ville",
        )
    )
    cpks = [f.cout_par_km for f in faits_tri if f.cout_par_km] or [1]
    meilleur = min(cpks)
    tricycles = []
    for i, f in enumerate(faits_tri):
        eff = round(100 * meilleur / f.cout_par_km) if f.cout_par_km else 0
        tricycles.append({"f": f, "accent": _ACCENTS[i % len(_ACCENTS)], "ring": eff})

    # Décision à prendre : zone en marge négative 2 mois de suite.
    a_prec, m_prec = _mois_moins(annee, mois, 1)
    zones_neg = zones_marge_negative_deux_mois(annee, mois)
    ville_acteur = ville_de(acteur)
    if ville_acteur is not None:
        zones_neg = [z for z in zones_neg if z.ville_id == ville_acteur.pk]
    decision = None
    if zones_neg:
        z = zones_neg[0]
        f_courant = FaitZoneMois.objects.filter(zone=z, annee=annee, mois=mois).first()
        f_prec = FaitZoneMois.objects.filter(zone=z, annee=a_prec, mois=m_prec).first()
        decision = {"zone": z, "courant": f_courant, "prec": f_prec,
                    "clients": doms_par_zone.get(z.id, 0)}

    # KPIs.
    mobile = restreindre(
        Paiement.objects.filter(moyen=MoyenPaiement.MOBILE_MONEY), acteur, chemin="client__ville"
    )
    n_mobile = mobile.count()
    n_impayes = mobile.filter(statut__in=[StatutPaiement.EN_ATTENTE, StatutPaiement.ECHOUE]).count()
    doms_abonnes = doms_ville.filter(abonnements__isnull=False).distinct().count()
    doms_renouv = (
        doms_ville.annotate(na=Count("abonnements")).filter(na__gte=2).count()
    )
    km_total = sum(f.km for f in faits_tri)

    ctx = {
        "periode": dt.date(annee, mois, 1),
        "lignes": lignes,
        "serie": serie,
        "serie_path": serie_path,
        "tricycles": tricycles,
        "decision": decision,
        "total_rev": total_rev, "total_cout": total_cout, "total_marge": total_marge,
        "marge_m": f"{total_marge / 1_000_000:.2f}".replace(".", ",") if total_marge else "0",
        "marge_pct": round(100 * total_marge / total_rev) if total_rev else 0,
        "cout_collecte": round(total_cout / total_eff) if total_eff else 0,
        "renouvellement": round(100 * doms_renouv / doms_abonnes) if doms_abonnes else 0,
        "impayes_pct": round(100 * n_impayes / n_mobile, 1) if n_mobile else 0,
        "densite": round(total_eff / km_total, 1) if km_total else 0,
        "n_zones": len(lignes),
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
