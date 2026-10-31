"""Indicateurs du pilote (plan de construction, Étape 6).

Mesure, sur une période et une zone optionnelle, ce qui dimensionne l'exploitation avant
l'argent réel : **taux de réalisation** (porte de sortie ≥ 98 %), **N foyers/jour**, km,
voyages à la décharge, part de validations par photo. Service de lecture seule : aucune
écriture, aucune règle métier déplacée ici.

Limite connue : les passages **rejetés par le géorepérage** ne sont pas persistés (le service
`valider_passage` lève avant d'enregistrer un `Passage`), donc on ne peut pas les compter ici ;
on expose à la place les passages **suspects** (validations par photo) comme signal anti-fraude.
"""

from __future__ import annotations

import datetime as dt

from apps.collectes.models import (
    MethodePassage,
    Passage,
    PriseService,
    StatutPassage,
    VidageDecharge,
)
from apps.planification.models import CollectePlanifiee, StatutCollecte


def _taux(numerateur: int, denominateur: int) -> float | None:
    return round(100 * numerateur / denominateur, 1) if denominateur else None


def indicateurs_pilote(*, debut: dt.date, fin: dt.date, zone=None) -> dict:
    """Agrège les indicateurs du pilote sur `[debut, fin]` (bornes incluses)."""
    collectes = CollectePlanifiee.objects.filter(date_effective__gte=debut, date_effective__lte=fin)
    prises = PriseService.objects.filter(
        tournee__date__gte=debut, tournee__date__lte=fin, km_arrivee__isnull=False
    )
    vidages = VidageDecharge.objects.filter(tournee__date__gte=debut, tournee__date__lte=fin)
    passages = Passage.objects.filter(
        collecte__date_effective__gte=debut, collecte__date_effective__lte=fin
    )
    if zone is not None:
        collectes = collectes.filter(tournee__zone=zone)
        prises = prises.filter(tournee__zone=zone)
        vidages = vidages.filter(tournee__zone=zone)
        passages = passages.filter(collecte__tournee__zone=zone)

    effectuees = collectes.filter(statut=StatutCollecte.EFFECTUEE)
    n_eff = effectuees.count()
    n_man = collectes.filter(statut=StatutCollecte.MANQUEE).count()
    n_dus = n_eff + n_man  # arrêts dus sur la période (hors annulés/retirés)

    # N foyers par jour : domiciles distincts collectés / jours de collecte effectifs.
    jours_collecte = effectuees.values("date_effective").distinct().count()
    foyers = effectuees.values("domicile").distinct().count()

    km_total = sum((p.km_arrivee - p.km_depart) for p in prises)

    collectes_ok = passages.filter(statut=StatutPassage.COLLECTE)
    n_ok = collectes_ok.count()
    n_photo = collectes_ok.filter(methode=MethodePassage.PHOTO).count()
    n_suspects = collectes_ok.filter(suspect=True).count()

    return {
        "debut": debut,
        "fin": fin,
        "zone": zone,
        "effectuees": n_eff,
        "manquees": n_man,
        "planifiees_restantes": collectes.filter(statut=StatutCollecte.PLANIFIEE).count(),
        "dus": n_dus,
        "taux_realisation": _taux(n_eff, n_dus),  # porte de sortie ≥ 98 %
        "jours_collecte": jours_collecte,
        "foyers": foyers,
        "n_foyers_par_jour": round(foyers / jours_collecte, 1) if jours_collecte else 0.0,
        "km_total": km_total,
        "voyages_decharge": vidages.count(),
        "validations": n_ok,
        "validations_photo": n_photo,
        "part_photo": _taux(n_photo, n_ok),
        "passages_suspects": n_suspects,
    }


def par_semaine(*, debut: dt.date, fin: dt.date, zone=None) -> list[dict]:
    """Découpe la période en semaines (lundi→dimanche) et mesure chacune (§5 : « chaque semaine »)."""
    semaines: list[dict] = []
    # Démarre au lundi de la semaine de `debut`.
    curseur = debut - dt.timedelta(days=debut.weekday())
    while curseur <= fin:
        fin_semaine = min(curseur + dt.timedelta(days=6), fin)
        debut_semaine = max(curseur, debut)
        ind = indicateurs_pilote(debut=debut_semaine, fin=fin_semaine, zone=zone)
        ind["label"] = f"{debut_semaine:%d/%m} – {fin_semaine:%d/%m}"
        semaines.append(ind)
        curseur += dt.timedelta(days=7)
    return semaines
