"""Sélecteurs de suivi commercial : clients à relancer / à reconquérir (§7.6)."""

from __future__ import annotations

import datetime as dt

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.clients.models import Domicile
from apps.core.dates import aujourdhui

#: Au-delà de cette avance (jours), l'abonnement est « bien couvert » : rien à faire.
_HORIZON_RELANCE = 5
#: En-deçà (jours écoulés depuis l'expiration), on bascule de « relancer » à « reconquérir ».
_SEUIL_RECONQUETE = -14


def _item(domicile, fin: dt.date, jours: int) -> dict:
    return {
        "client": domicile.client.nom,
        "telephone": domicile.client.telephone,
        "domicile": domicile.repere or "(sans repère)",
        "zone": domicile.zone.code if domicile.zone_id else "",
        "fin": fin,
        "jours": jours,  # <0 = expiré depuis N jours ; >=0 = expire dans N jours
    }


def suivi_relance(*, aujourd: dt.date | None = None, ville=None) -> dict[str, list[dict]]:
    """Classe les domiciles ayant eu un abonnement en « à relancer » / « à reconquérir ».

    - **À relancer** : expire sous {H} jours ou expiré depuis moins de {R} jours (lead chaud).
    - **À reconquérir** : expiré depuis plus de {R} jours (lead froid).
    - Bien couvert (expire dans plus de {H} jours) : ignoré.

    `ville` restreint aux domiciles de cette ville (None = toutes, accès global).
    """
    auj = aujourd or aujourdhui()
    a_relancer: list[dict] = []
    a_reconquerir: list[dict] = []

    domiciles = (
        Domicile.objects.filter(abonnements__statut=StatutAbonnement.ACTIF)
        .distinct()
        .select_related("client", "zone")
    )
    if ville is not None:
        domiciles = domiciles.filter(client__ville=ville)
    for domicile in domiciles:
        fins = [
            a.fin for a in Abonnement.objects.filter(domicile=domicile, statut=StatutAbonnement.ACTIF)
        ]
        if not fins:
            continue
        fin = max(fins)
        jours = (fin - auj).days
        if jours > _HORIZON_RELANCE:
            continue  # bien couvert (abonnement en cours ou renouvelé)
        item = _item(domicile, fin, jours)
        (a_relancer if jours >= _SEUIL_RECONQUETE else a_reconquerir).append(item)

    a_relancer.sort(key=lambda x: x["jours"])
    a_reconquerir.sort(key=lambda x: x["jours"])
    return {"a_relancer": a_relancer, "a_reconquerir": a_reconquerir}
