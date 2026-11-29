"""Écran back-office des zones (liste + aperçu). Lecture seule à ce stade."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.gis.geos import GEOSGeometry, MultiPolygon
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from apps.comptes.acces import restreindre, ville_de
from apps.core.backoffice import acteur_courant
from apps.core.exceptions import ErreurMetier
from apps.zones.models import Zone
from apps.zones.services import creer_zone

JOURS_COURTS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]


def _libelle_jours(jours: list[int]) -> str:
    return " ".join(JOURS_COURTS[j] for j in sorted(jours) if 0 <= j <= 6) or "—"


def zones_liste(request):
    zones = restreindre(
        Zone.objects.annotate(nb_domiciles=Count("domiciles")).order_by("code"),
        acteur_courant(request),
        chemin="ville",
    )
    lignes = []
    for z in zones:
        centre = z.polygone.centroid if z.polygone else None
        lignes.append(
            {
                "zone": z,
                "jours": _libelle_jours(z.jours),
                "nb_domiciles": z.nb_domiciles,
                "remplissage": (
                    round(100 * z.nb_domiciles / z.capacite_cible) if z.capacite_cible else None
                ),
                "centre": f"{centre.y:.4f}, {centre.x:.4f}" if centre else "—",
            }
        )
    ctx = {
        "lignes": lignes,
        "total": zones.count(),
        "actives": zones.filter(actif=True).count(),
    }
    return render(request, "zones/liste.html", ctx)


@require_http_methods(["GET", "POST"])
def zone_nouvelle(request):
    """Création d'une zone : polygone dessiné sur la carte (GeoJSON) + métadonnées."""
    donnees = {"code": "", "nom": "", "prix_plancher": "", "capacite_cible": "", "jours": [], "geojson": ""}
    if request.method == "POST":
        donnees["code"] = (request.POST.get("code") or "").strip()
        donnees["nom"] = (request.POST.get("nom") or "").strip()
        donnees["prix_plancher"] = request.POST.get("prix_plancher") or ""
        donnees["capacite_cible"] = request.POST.get("capacite_cible") or ""
        # Les jours de collecte ne se saisissent plus sur la zone : ils sont définis par les
        # passages des tricycles (écran Flotte). Une zone neuve démarre donc sans jour.
        donnees["jours"] = []
        donnees["geojson"] = request.POST.get("geojson") or ""
        try:
            if not donnees["geojson"]:
                raise ValidationError("Dessine d'abord le polygone de la zone sur la carte.")
            geom = GEOSGeometry(donnees["geojson"], srid=4326)
            if geom.geom_type == "Polygon":
                geom = MultiPolygon(geom)
            elif geom.geom_type != "MultiPolygon":
                raise ValidationError("La géométrie doit être un polygone.")
            zone = creer_zone(
                code=donnees["code"],
                nom=donnees["nom"],
                polygone=geom,
                jours=donnees["jours"],
                prix_plancher=int(donnees["prix_plancher"] or 0),
                capacite_cible=int(donnees["capacite_cible"] or 0),
                # Superviseur : sa ville ; administrateur global : ville par défaut (choix fin
                # via l'admin Django). Évite qu'une zone atterrisse dans une autre ville.
                ville=ville_de(acteur_courant(request)),
            )
        except (ErreurMetier, ValidationError, ValueError) as exc:
            message = exc.message if isinstance(exc, ErreurMetier) else str(exc)
            messages.error(request, message)
        else:
            messages.success(request, f"Zone {zone.code} créée.")
            return redirect("zones:liste")
    ctx = {"d": donnees, "jours_choix": list(enumerate(JOURS_COURTS))}
    return render(request, "zones/nouvelle.html", ctx)
