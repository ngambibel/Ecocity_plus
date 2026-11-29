"""Écran back-office flotte : fiches tricycles, pannes, pleins, maintenance — §8 (maquette Flotte)."""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.comptes.acces import acces_global, assert_meme_ville, restreindre, ville_de
from apps.comptes.models import Role, Utilisateur
from apps.comptes.services import creer_collecteur
from apps.core.backoffice import acteur_courant, adresse_ip
from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurMetier
from apps.flotte.models import Maintenance, Panne, PleinCarburant, StatutTricycle, Tricycle
from apps.flotte.services import affecter_tricycle_attitre, creer_tricycle
from apps.rapports.models import FaitTricycleMois
from apps.zones.models import Ville, Zone

_ACCENTS = ["", "cy", "mint"]

_CHIP_STATUT = {
    StatutTricycle.DISPONIBLE: ("ok", "Disponible"),
    StatutTricycle.EN_PANNE: ("bad", "Hors service"),
    StatutTricycle.MAINTENANCE: ("warn", "Maintenance"),
    StatutTricycle.HORS_SERVICE: ("bad", "Hors service"),
}


def _plans_progres(tricycle):
    """Progression de chaque plan de maintenance du tricycle (km/jours depuis le dernier)."""
    auj = aujourdhui()
    plans = []
    for plan in tricycle.plans_maintenance.filter(actif=True):
        derniere = Maintenance.objects.filter(tricycle=tricycle, plan=plan).order_by("-date").first()
        pct, reste, unite, warn = 0, None, "", False
        if plan.seuil_km:
            km_depuis = tricycle.km - (derniere.km or 0 if derniere else 0)
            pct = min(100, round(100 * km_depuis / plan.seuil_km)) if plan.seuil_km else 0
            reste, unite = max(0, plan.seuil_km - km_depuis), "km"
        elif plan.seuil_jours:
            jours = (auj - derniere.date).days if derniere else plan.seuil_jours
            pct = min(100, round(100 * jours / plan.seuil_jours)) if plan.seuil_jours else 0
            reste, unite = max(0, plan.seuil_jours - jours), "j"
        warn = pct >= 90
        plans.append({"plan": plan, "pct": pct, "reste": reste, "unite": unite, "warn": warn, "depasse": pct >= 100})
    return plans


def flotte_liste(request):
    acteur = acteur_courant(request)
    auj = aujourdhui()
    annee, mois = (auj.year - 1, 12) if auj.month == 1 else (auj.year, auj.month - 1)
    faits = {
        f.tricycle_id: f
        for f in restreindre(
            FaitTricycleMois.objects.filter(annee=annee, mois=mois), acteur, chemin="tricycle__ville"
        )
    }
    tricycles = list(
        restreindre(Tricycle.objects.select_related("zone").order_by("code"), acteur, chemin="ville")
    )

    cartes = []
    for i, t in enumerate(tricycles):
        plans = _plans_progres(t)
        prochain = min(plans, key=lambda p: p["pct"] and -p["pct"] or 0, default=None)
        # Plan le plus avancé (plus proche de l'échéance) pour la barre.
        avance = max(plans, key=lambda p: p["pct"], default=None)
        chip_cls, chip_lbl = _CHIP_STATUT.get(t.statut, ("mute", t.get_statut_display()))
        cartes.append({
            "t": t, "accent": _ACCENTS[i % len(_ACCENTS)],
            "chip_cls": chip_cls, "chip_lbl": chip_lbl,
            "avance": avance, "prochain": prochain,
        })

    pannes = list(
        restreindre(
            Panne.objects.filter(resolue=False).select_related("tricycle", "tournee__zone"),
            acteur,
            chemin="tricycle__ville",
        )
    )
    pleins = list(
        restreindre(
            PleinCarburant.objects.select_related("tricycle", "par").order_by("-date", "-cree_le"),
            acteur,
            chemin="tricycle__ville",
        )[:8]
    )

    # Fiche détaillée : tricycle en panne sinon le premier.
    cible = next((t for t in tricycles if t.statut == StatutTricycle.EN_PANNE), tricycles[0] if tricycles else None)
    fiche = None
    if cible:
        fiche = {"t": cible, "fait": faits.get(cible.id), "plans": _plans_progres(cible)}

    # Collecteurs de la ville et leur tricycle attitré (section affectation).
    collecteurs = list(
        restreindre(
            Utilisateur.objects.filter(role=Role.COLLECTEUR, is_active=True)
            .prefetch_related("tricycles_attitres")
            .order_by("nom", "telephone"),
            acteur,
            chemin="ville",
        )
    )
    lignes_collecteurs = [
        {"c": c, "attitre": c.tricycles_attitres.all()[0] if c.tricycles_attitres.all() else None}
        for c in collecteurs
    ]

    return render(request, "flotte/liste.html", {
        "cartes": cartes,
        "total": len(cartes),
        "periode_label": f"{mois:02d}/{annee}",
        "pannes": pannes,
        "pleins": pleins,
        "fiche": fiche,
        "collecteurs": lignes_collecteurs,
        "tricycles": tricycles,
    })


# --- Création et affectation (back-office gérant) ------------------------------------------


def _villes_pour(acteur):
    """Villes où le gérant peut créer : toutes (admin global) ou sa seule ville."""
    if acces_global(acteur):
        return list(Ville.objects.order_by("nom"))
    ville = ville_de(acteur)
    return [ville] if ville is not None else []


def _ville_choisie(request, acteur):
    """Ville retenue pour une création : celle du superviseur, ou celle choisie par l'admin."""
    if not acces_global(acteur):
        return ville_de(acteur)
    vid = request.POST.get("ville") or request.GET.get("ville")
    return Ville.objects.filter(pk=vid).first() if vid else None


@require_http_methods(["GET", "POST"])
def tricycle_nouveau(request):
    """Ajoute un tricycle (gérant). Ville = celle du superviseur, ou choisie par l'admin."""
    acteur = acteur_courant(request)
    villes = _villes_pour(acteur)
    d = {"code": "", "immatriculation": "", "zone": "", "cout_acquisition": "", "ville": ""}
    if request.method == "POST":
        d |= {k: (request.POST.get(k) or "").strip() for k in d}
        ville = _ville_choisie(request, acteur)
        zone = None
        try:
            if ville is None:
                raise ErreurMetier("Choisis une ville.")
            if d["zone"]:
                zone = get_object_or_404(Zone, pk=d["zone"])
                assert_meme_ville(acteur, zone, chemin="ville")
            tricycle = creer_tricycle(
                ville=ville, code=d["code"], immatriculation=d["immatriculation"], zone=zone,
                cout_acquisition=int(d["cout_acquisition"] or 0),
                acteur=acteur, adresse_ip=adresse_ip(request),
            )
        except (ErreurMetier, ValueError) as exc:
            messages.error(request, getattr(exc, "message", None) or str(exc))
        else:
            messages.success(request, f"Tricycle {tricycle.code} créé.")
            return redirect("flotte_web:liste")
    zones = restreindre(Zone.objects.order_by("code"), acteur, chemin="ville")
    return render(request, "flotte/tricycle_nouveau.html", {
        "d": d, "villes": villes, "multi_villes": acces_global(acteur), "zones": zones,
    })


@require_http_methods(["GET", "POST"])
def collecteur_nouveau(request):
    """Ajoute un collecteur (gérant) et, au choix, lui attitre un tricycle de sa ville."""
    acteur = acteur_courant(request)
    villes = _villes_pour(acteur)
    d = {"nom": "", "telephone": "", "ville": "", "tricycle": ""}
    if request.method == "POST":
        d |= {k: (request.POST.get(k) or "").strip() for k in d}
        mot_de_passe = request.POST.get("mot_de_passe") or ""
        ville = _ville_choisie(request, acteur)
        try:
            if ville is None:
                raise ErreurMetier("Choisis une ville.")
            collecteur = creer_collecteur(
                ville=ville, telephone=d["telephone"], nom=d["nom"], mot_de_passe=mot_de_passe,
                acteur=acteur, adresse_ip=adresse_ip(request),
            )
            if d["tricycle"]:
                tricycle = get_object_or_404(Tricycle, pk=d["tricycle"])
                assert_meme_ville(acteur, tricycle, chemin="ville")
                affecter_tricycle_attitre(
                    tricycle, collecteur, acteur=acteur, adresse_ip=adresse_ip(request)
                )
        except (ErreurMetier, ValueError) as exc:
            messages.error(request, getattr(exc, "message", None) or str(exc))
        else:
            messages.success(request, f"Collecteur {collecteur.nom or collecteur.telephone} créé.")
            return redirect("flotte_web:liste")
    tricycles = restreindre(
        Tricycle.objects.filter(actif=True, collecteur_attitre__isnull=True).order_by("code"),
        acteur, chemin="ville",
    )
    return render(request, "flotte/collecteur_nouveau.html", {
        "d": d, "villes": villes, "multi_villes": acces_global(acteur), "tricycles": tricycles,
    })


@require_POST
def collecteur_affecter_tricycle(request):
    """(Ré)affecte un tricycle attitré à un collecteur existant (ou le retire si tricycle vide)."""
    acteur = acteur_courant(request)
    collecteur = get_object_or_404(Utilisateur, pk=request.POST.get("collecteur"), role=Role.COLLECTEUR)
    assert_meme_ville(acteur, collecteur, chemin="ville")
    tid = request.POST.get("tricycle") or ""
    try:
        if tid:
            tricycle = get_object_or_404(Tricycle, pk=tid)
            assert_meme_ville(acteur, tricycle, chemin="ville")
            affecter_tricycle_attitre(tricycle, collecteur, acteur=acteur, adresse_ip=adresse_ip(request))
            messages.success(request, f"{tricycle.code} attitré à {collecteur.nom or collecteur.telephone}.")
        else:
            # Retirer : libérer le tricycle actuellement attitré à ce collecteur.
            actuel = Tricycle.objects.filter(collecteur_attitre=collecteur).first()
            if actuel is not None:
                affecter_tricycle_attitre(actuel, None, acteur=acteur, adresse_ip=adresse_ip(request))
            messages.success(request, "Affectation retirée.")
    except ErreurMetier as exc:
        messages.error(request, exc.message)
    return redirect("flotte_web:liste")


_JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]


@require_http_methods(["GET", "POST"])
def tricycle_passages(request, pk):
    """Écran « Zones & jours de passage » d'un tricycle (couvre plusieurs zones, un jour par zone).

    À l'enregistrement : recalcule les jours des zones touchées, régénère le programme des
    abonnements actifs et notifie les clients (service `definir_passages_tricycle`).
    """
    from apps.flotte.models import PassageTricycle
    from apps.flotte.services import definir_passages_tricycle

    acteur = acteur_courant(request)
    tricycle = get_object_or_404(Tricycle, pk=pk)
    assert_meme_ville(acteur, tricycle, chemin="ville")
    zones = list(restreindre(Zone.objects.order_by("code"), acteur, chemin="ville").filter(ville=tricycle.ville))

    if request.method == "POST":
        # Pour chaque zone, les jours cochés (name="jours_<zone_pk>", valeurs 0..6).
        affectations = []
        for zone in zones:
            jours = [int(j) for j in request.POST.getlist(f"jours_{zone.pk}") if j.isdigit()]
            if jours:
                affectations.append((zone, jours))
        try:
            resume = definir_passages_tricycle(
                tricycle=tricycle, affectations=affectations,
                acteur=acteur, adresse_ip=adresse_ip(request),
            )
        except ErreurMetier as exc:
            messages.error(request, exc.message)
        else:
            messages.success(
                request,
                f"Passages de {tricycle.code} enregistrés. "
                f"{resume['abonnements_recalcules']} programme(s) client recalculé(s) et notifié(s).",
            )
            return redirect("flotte_web:tricycle-passages", pk=tricycle.pk)

    actuels = {p.zone_id: set(p.jours) for p in PassageTricycle.objects.filter(tricycle=tricycle)}
    lignes = [
        {
            "zone": z,
            "jours": [
                {"val": i, "nom": nom, "coche": i in actuels.get(z.pk, set())}
                for i, nom in enumerate(_JOURS)
            ],
        }
        for z in zones
    ]
    return render(request, "flotte/tricycle_passages.html", {
        "tricycle": tricycle, "lignes": lignes,
    })
