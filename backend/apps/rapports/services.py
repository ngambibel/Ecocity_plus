"""Calcul des agrégats (plan Étape 8).

- **Revenu reconnu par collecte** : valeur d'une collecte = montant de l'abonnement ÷ collectes
  réelles de la période (réutilise `reclamations.services.valeur_collecte`).
- **Imputation** par tournée : carburant + maintenance + amortissement + salaire. Les charges
  d'un tricycle (ou le salaire d'un collecteur) sur une journée sont **réparties** entre ses
  tournées du jour pour éviter tout double comptage dans les rollups de zone.

Tout est **idempotent** (`update_or_create`) : la tâche de 2 h peut être rejouée sans fausser.
"""

from __future__ import annotations

import datetime as dt

from django.conf import settings
from django.db import transaction
from django.db.models import Sum

from apps.flotte.models import Maintenance, PleinCarburant
from apps.planification.models import StatutCollecte, Tournee
from apps.rapports.models import (
    FaitCollecteurMois,
    FaitTourneeJour,
    FaitTricycleMois,
    FaitZoneJour,
    FaitZoneMois,
)
from apps.reclamations.services import valeur_collecte


def _salaire_jour() -> int:
    return int(getattr(settings, "SALAIRE_JOUR_COLLECTEUR", 0))


def _bornes_mois(annee: int, mois: int) -> tuple[dt.date, dt.date]:
    debut = dt.date(annee, mois, 1)
    fin = dt.date(annee + (mois == 12), (mois % 12) + 1, 1)  # 1er du mois suivant (exclusif)
    return debut, fin


def _mois_precedent(annee: int, mois: int) -> tuple[int, int]:
    return (annee - 1, 12) if mois == 1 else (annee, mois - 1)


def zones_marge_negative_deux_mois(annee: int, mois: int) -> list:
    """Zones en marge négative sur (annee, mois) **et** le mois précédent (§8, décision à prendre)."""
    from apps.rapports.models import FaitZoneMois

    a_prec, m_prec = _mois_precedent(annee, mois)
    neg_courant = set(
        FaitZoneMois.objects.filter(annee=annee, mois=mois, marge__lt=0).values_list("zone_id", flat=True)
    )
    neg_precedent = set(
        FaitZoneMois.objects.filter(annee=a_prec, mois=m_prec, marge__lt=0).values_list("zone_id", flat=True)
    )
    ids = neg_courant & neg_precedent
    from apps.zones.models import Zone

    return list(Zone.objects.filter(id__in=ids).order_by("code"))


@transaction.atomic
def calculer_faits_jour(jour: dt.date) -> int:
    """(Re)calcule FaitTourneeJour et FaitZoneJour pour une journée. Renvoie le nb de tournées."""
    tournees = list(
        Tournee.objects.filter(date=jour).select_related("zone", "collecteur", "tricycle")
    )
    # Nombre de tournées par tricycle / collecteur ce jour (pour répartir les charges).
    n_par_tricycle: dict = {}
    n_par_collecteur: dict = {}
    for t in tournees:
        if t.tricycle_id:
            n_par_tricycle[t.tricycle_id] = n_par_tricycle.get(t.tricycle_id, 0) + 1
        if t.collecteur_id:
            n_par_collecteur[t.collecteur_id] = n_par_collecteur.get(t.collecteur_id, 0) + 1

    for t in tournees:
        collectes = list(t.collectes.all())
        n_eff = sum(1 for c in collectes if c.statut == StatutCollecte.EFFECTUEE)
        n_man = sum(1 for c in collectes if c.statut == StatutCollecte.MANQUEE)
        revenu = sum(valeur_collecte(c) for c in collectes if c.statut == StatutCollecte.EFFECTUEE)

        carburant = maintenance = amortissement = 0
        if t.tricycle_id:
            part = n_par_tricycle[t.tricycle_id]
            carburant = _somme(PleinCarburant, tricycle_id=t.tricycle_id, date=jour) // part
            maintenance = _somme(Maintenance, tricycle_id=t.tricycle_id, date=jour) // part
            amortissement = (t.tricycle.amortissement_mensuel // 30) // part
        salaire = (_salaire_jour() // n_par_collecteur[t.collecteur_id]) if t.collecteur_id else 0

        km = 0
        prise = getattr(t, "prise_service", None)
        if prise is not None and prise.km_arrivee is not None:
            km = max(0, prise.km_arrivee - prise.km_depart)

        cout_total = carburant + maintenance + amortissement + salaire
        FaitTourneeJour.objects.update_or_create(
            tournee=t,
            defaults={
                "date": jour, "zone": t.zone, "collecteur": t.collecteur, "tricycle": t.tricycle,
                "n_effectuees": n_eff, "n_manquees": n_man, "km": km, "revenu": revenu,
                "cout_carburant": carburant, "cout_maintenance": maintenance,
                "cout_amortissement": amortissement, "cout_salaire": salaire,
                "cout_total": cout_total, "marge": revenu - cout_total,
            },
        )

    # Rollup zone/jour depuis les faits tournée du jour.
    zones = {t.zone_id for t in tournees}
    for zone_id in zones:
        faits = FaitTourneeJour.objects.filter(date=jour, zone_id=zone_id)
        agg = faits.aggregate(
            eff=Sum("n_effectuees"), man=Sum("n_manquees"), rev=Sum("revenu"), cout=Sum("cout_total")
        )
        rev = agg["rev"] or 0
        cout = agg["cout"] or 0
        FaitZoneJour.objects.update_or_create(
            zone_id=zone_id, date=jour,
            defaults={
                "n_tournees": faits.count(), "n_effectuees": agg["eff"] or 0,
                "n_manquees": agg["man"] or 0, "revenu": rev, "cout_total": cout, "marge": rev - cout,
            },
        )
    return len(tournees)


def _somme(modele, **filtres) -> int:
    return modele.objects.filter(**filtres).aggregate(s=Sum("cout"))["s"] or 0


@transaction.atomic
def calculer_faits_mois(annee: int, mois: int) -> None:
    """(Re)calcule les rollups mensuels zone / collecteur / tricycle."""
    debut, fin = _bornes_mois(annee, mois)
    faits_jour = FaitTourneeJour.objects.filter(date__gte=debut, date__lt=fin)

    # Zone/mois (depuis FaitZoneJour).
    zj = FaitZoneJour.objects.filter(date__gte=debut, date__lt=fin)
    for zone_id in {f.zone_id for f in zj}:
        agg = zj.filter(zone_id=zone_id).aggregate(
            eff=Sum("n_effectuees"), man=Sum("n_manquees"), rev=Sum("revenu"), cout=Sum("cout_total")
        )
        rev, cout = agg["rev"] or 0, agg["cout"] or 0
        FaitZoneMois.objects.update_or_create(
            zone_id=zone_id, annee=annee, mois=mois,
            defaults={"n_effectuees": agg["eff"] or 0, "n_manquees": agg["man"] or 0,
                      "revenu": rev, "cout_total": cout, "marge": rev - cout},
        )

    # Collecteur/mois.
    for coll_id in {f.collecteur_id for f in faits_jour if f.collecteur_id}:
        agg = faits_jour.filter(collecteur_id=coll_id).aggregate(
            eff=Sum("n_effectuees"), man=Sum("n_manquees"), rev=Sum("revenu")
        )
        FaitCollecteurMois.objects.update_or_create(
            collecteur_id=coll_id, annee=annee, mois=mois,
            defaults={"n_effectuees": agg["eff"] or 0, "n_manquees": agg["man"] or 0, "revenu": agg["rev"] or 0},
        )

    # Tricycle/mois (km depuis les faits, litres/coûts depuis les saisies brutes).
    tri_ids = {f.tricycle_id for f in faits_jour if f.tricycle_id}
    for tri_id in tri_ids:
        km = faits_jour.filter(tricycle_id=tri_id).aggregate(s=Sum("km"))["s"] or 0
        pleins = PleinCarburant.objects.filter(tricycle_id=tri_id, date__gte=debut, date__lt=fin)
        maint = Maintenance.objects.filter(tricycle_id=tri_id, date__gte=debut, date__lt=fin)
        FaitTricycleMois.objects.update_or_create(
            tricycle_id=tri_id, annee=annee, mois=mois,
            defaults={
                "km": km,
                "litres": pleins.aggregate(s=Sum("litres"))["s"] or 0.0,
                "cout_carburant": pleins.aggregate(s=Sum("cout"))["s"] or 0,
                "cout_maintenance": maint.aggregate(s=Sum("cout"))["s"] or 0,
            },
        )
