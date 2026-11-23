"""Écran back-office « Indicateurs du pilote » (lecture seule, Voie A)."""

from __future__ import annotations

import datetime as dt

from django.shortcuts import render

from apps.comptes.acces import assert_meme_ville, restreindre
from apps.core.backoffice import acteur_courant
from apps.core.dates import aujourdhui
from apps.pilote.services import indicateurs_pilote, par_semaine
from apps.zones.models import Zone

#: Fenêtre par défaut : 4 semaines (durée du pilote).
_FENETRE_JOURS = 27


def _date(param: str | None, defaut: dt.date) -> dt.date:
    if not param:
        return defaut
    try:
        return dt.date.fromisoformat(param)
    except ValueError:
        return defaut


def pilote(request):
    fin = _date(request.GET.get("fin"), aujourdhui())
    debut = _date(request.GET.get("debut"), fin - dt.timedelta(days=_FENETRE_JOURS))
    if debut > fin:
        debut, fin = fin, debut

    acteur = acteur_courant(request)
    zones_visibles = restreindre(Zone.objects.order_by("code"), acteur, chemin="ville")

    code_zone = request.GET.get("zone") or ""
    zone = Zone.objects.filter(code=code_zone).first() if code_zone else None
    if zone is not None:
        assert_meme_ville(acteur, zone, chemin="ville")

    ctx = {
        "global": indicateurs_pilote(debut=debut, fin=fin, zone=zone),
        "semaines": par_semaine(debut=debut, fin=fin, zone=zone),
        "zones": zones_visibles,
        "zone_active": code_zone,
        "debut": debut,
        "fin": fin,
        "seuil_realisation": 98,
    }
    return render(request, "pilote/tableau.html", ctx)
