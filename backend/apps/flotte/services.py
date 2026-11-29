"""Services flotte : affectation tricycle, carburant, maintenance, pannes (plan Étape 8).

Règles clés :
- l'affectation d'un tricycle suit les mêmes garde-fous que celle du collecteur
  (disponible, pas sur une tournée clôturée, pas deux zones le même jour) ;
- une **panne en tournée** déclenche une **réaffectation** vers un tricycle disponible, sinon
  un **report au dimanche** des arrêts non faits.
"""

from __future__ import annotations

import datetime as dt

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.comptes.models import Role
from apps.core.dates import aujourdhui, maintenant
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.flotte.models import (
    Maintenance,
    Panne,
    PlanMaintenance,
    PleinCarburant,
    StatutTricycle,
    Tricycle,
)
from apps.planification.models import CollectePlanifiee, StatutCollecte, StatutTournee, Tournee


# --- Zones & jours de passage d'un tricycle (programme de collecte) -----------------------
def recomputer_jours_zone(zone) -> list[int]:
    """Recalcule `Zone.jours` = **union** des jours de passage des tricycles **actifs** couvrant
    la zone. C'est cette valeur qui génère le programme de collecte des clients. Sauvegarde si
    elle change. Une zone sans aucun passage n'a **aucun** jour (donc plus de collecte générée)."""
    from apps.flotte.models import PassageTricycle

    jours: set[int] = set()
    for passage in PassageTricycle.objects.filter(zone=zone, tricycle__actif=True):
        jours.update(j for j in passage.jours if 0 <= j <= 6)
    nouveaux = sorted(jours)
    if nouveaux != list(zone.jours or []):
        zone.jours = nouveaux
        zone.save(update_fields=["jours", "modifie_le"])
    return nouveaux


def _valider_affectations(tricycle, affectations):
    """Valide/nettoie une liste de (zone, jours) : même ville, jours 0–6, **une zone max par jour**.

    Renvoie la liste nettoyée [(zone, jours triés)], en ignorant les zones sans aucun jour.
    """
    jour_vu: dict[int, object] = {}
    nettoyees: list[tuple[object, list[int]]] = []
    for zone, jours in affectations:
        if zone.ville_id != tricycle.ville_id:
            raise ErreurValidation(f"La zone {zone.code} n'appartient pas à la ville du tricycle.")
        js = sorted({int(j) for j in jours})
        for j in js:
            if not 0 <= j <= 6:
                raise ErreurValidation("Jour de passage invalide (0 = lundi … 6 = dimanche).")
            if j in jour_vu and jour_vu[j] is not zone:
                raise ErreurConflit(
                    "Un tricycle ne peut pas couvrir deux zones le même jour."
                )
            jour_vu[j] = zone
        if js:
            nettoyees.append((zone, js))
    return nettoyees


@transaction.atomic
def definir_passages_tricycle(*, tricycle, affectations, acteur=None, adresse_ip=None) -> dict:
    """Définit les **zones et jours de passage** d'un tricycle (remplace tous ses passages).

    Effets (dans une transaction) : met à jour les passages, **recalcule `Zone.jours`** des zones
    touchées (anciennes ∪ nouvelles), puis **régénère le programme de collecte** des abonnements
    **actifs** de ces zones (idempotent, ne touche pas aux collectes effectuées/manquées). Après
    commit, **notifie les clients concernés par push**.

    `affectations` : itérable de `(zone, jours)`. Retourne un récapitulatif.
    """
    from apps.abonnements.models import Abonnement, StatutAbonnement
    from apps.flotte.models import PassageTricycle
    from apps.planification.services import generer_programme
    from apps.zones.models import Zone

    nettoyees = _valider_affectations(tricycle, list(affectations))

    anciennes = set(
        PassageTricycle.objects.filter(tricycle=tricycle).values_list("zone_id", flat=True)
    )
    PassageTricycle.objects.filter(tricycle=tricycle).delete()
    nouvelles = set()
    for zone, js in nettoyees:
        PassageTricycle.objects.create(tricycle=tricycle, zone=zone, jours=js)
        nouvelles.add(zone.pk)

    zones_touchees_ids = anciennes | nouvelles
    for zone in Zone.objects.filter(pk__in=zones_touchees_ids):
        recomputer_jours_zone(zone)

    # Régénère le programme des abonnements actifs des zones touchées (zone fraîche lue par
    # generer_programme : on ne précharge PAS domicile__zone pour éviter des jours périmés).
    abonnements_ids: list[str] = []
    for abo in Abonnement.objects.filter(
        domicile__zone_id__in=zones_touchees_ids, statut=StatutAbonnement.ACTIF
    ):
        generer_programme(abo)
        abonnements_ids.append(str(abo.pk))

    journaliser(
        acteur=acteur, action=Action.PASSAGE_TRICYCLE, objet=tricycle,
        apres={
            "zones": {z.code: js for z, js in nettoyees},
            "abonnements_recalcules": len(abonnements_ids),
        },
        adresse_ip=adresse_ip,
    )

    if abonnements_ids:
        _planifier_push_programme(abonnements_ids)

    codes = sorted(Zone.objects.filter(pk__in=zones_touchees_ids).values_list("code", flat=True))
    return {"zones_touchees": codes, "abonnements_recalcules": len(abonnements_ids)}


def _planifier_push_programme(abonnement_ids: list[str]) -> None:
    """Programme l'envoi push « programme modifié » après commit (best-effort)."""
    from apps.flotte.tasks import notifier_programme_modifie

    def _envoyer():
        try:
            notifier_programme_modifie.delay(abonnement_ids)
        except Exception:  # noqa: BLE001 — un courtier indisponible ne casse pas l'édition
            pass

    transaction.on_commit(_envoyer)


def _prochain_dimanche(apres: dt.date) -> dt.date:
    """Premier dimanche strictement après `apres` (weekday 6)."""
    delta = (6 - apres.weekday()) % 7
    return apres + dt.timedelta(days=delta or 7)


@transaction.atomic
def affecter_tricycle(tournee: Tournee, tricycle: Tricycle, *, acteur=None, adresse_ip=None) -> Tournee:
    """Affecte un tricycle à une tournée (mêmes garde-fous que l'affectation collecteur)."""
    if not tricycle.disponible:
        raise ErreurValidation(f"Le tricycle {tricycle.code} n'est pas disponible.")
    if tournee.statut == StatutTournee.CLOTUREE:
        raise ErreurConflit("Tournée clôturée : affectation impossible.")
    conflit = (
        Tournee.objects.filter(tricycle=tricycle, date=tournee.date)
        .exclude(pk=tournee.pk)
        .exclude(zone=tournee.zone)
        .exists()
    )
    if conflit:
        raise ErreurConflit(
            f"Le tricycle {tricycle.code} est déjà affecté à une autre zone ce jour-là."
        )
    avant = tournee.tricycle.code if tournee.tricycle else None
    tournee.tricycle = tricycle
    tournee.save(update_fields=["tricycle", "modifie_le"])
    journaliser(
        acteur=acteur, action=Action.REAFFECTATION, objet=tournee,
        avant={"tricycle": avant}, apres={"tricycle": tricycle.code}, adresse_ip=adresse_ip,
    )
    return tournee


@transaction.atomic
def creer_tricycle(
    *, ville, code: str, immatriculation: str = "", zone=None,
    cout_acquisition: int = 0, amortissement_mois: int = 36, mis_en_service=None,
    acteur=None, adresse_ip=None,
) -> Tricycle:
    """Crée un tricycle rattaché à une ville (back-office gérant ou API agent).

    `ville` est obligatoire (cloisonnement) ; le code est unique en base. La zone, si fournie,
    doit appartenir à la même ville. Journalise la création.
    """
    if ville is None:
        raise ErreurValidation("Une ville est obligatoire pour créer un tricycle.")
    code = (code or "").strip()
    if not code:
        raise ErreurValidation("Le code du tricycle est obligatoire.")
    if zone is not None and zone.ville_id != ville.pk:
        raise ErreurValidation("La zone choisie n'appartient pas à cette ville.")
    if Tricycle.objects.filter(code=code).exists():
        raise ErreurConflit(f"Un tricycle porte déjà le code {code}.")
    tricycle = Tricycle(
        ville=ville, code=code, immatriculation=(immatriculation or "").strip(), zone=zone,
        cout_acquisition=cout_acquisition or 0, amortissement_mois=amortissement_mois or 36,
        mis_en_service=mis_en_service,
    )
    try:
        tricycle.full_clean()
    except ValidationError as exc:
        raise ErreurValidation("; ".join(f"{k} : {' '.join(v)}" for k, v in exc.message_dict.items())) from exc
    tricycle.save()
    journaliser(
        acteur=acteur, action=Action.CREATION_TRICYCLE, objet=tricycle,
        apres={"code": tricycle.code, "ville": ville.code}, adresse_ip=adresse_ip,
    )
    return tricycle


@transaction.atomic
def affecter_tricycle_attitre(tricycle: Tricycle, collecteur, *, acteur=None, adresse_ip=None) -> Tricycle:
    """Attitre un tricycle à un collecteur (son engin par défaut à la planification).

    Garde-fous : le compte doit être un **collecteur** de la **même ville** que le tricycle ;
    un collecteur ne peut être attitré qu'à **un seul** tricycle (l'ancien est libéré).
    `collecteur=None` retire l'affectation. Journalise.
    """
    avant = tricycle.collecteur_attitre_id
    if collecteur is not None:
        if getattr(collecteur, "role", None) != Role.COLLECTEUR:
            raise ErreurValidation("Seul un collecteur peut se voir attitrer un tricycle.")
        if not collecteur.is_active:
            raise ErreurValidation("Ce collecteur est désactivé.")
        if collecteur.ville_id != tricycle.ville_id:
            raise ErreurValidation("Le collecteur et le tricycle doivent être dans la même ville.")
        # Libère l'éventuel autre tricycle de ce collecteur (unicité « un tricycle par collecteur »).
        Tricycle.objects.filter(collecteur_attitre=collecteur).exclude(pk=tricycle.pk).update(
            collecteur_attitre=None
        )
    tricycle.collecteur_attitre = collecteur
    tricycle.save(update_fields=["collecteur_attitre", "modifie_le"])
    journaliser(
        acteur=acteur, action=Action.AFFECTATION_TRICYCLE, objet=tricycle,
        avant={"collecteur": str(avant) if avant else None},
        apres={"collecteur": str(collecteur.pk) if collecteur else None}, adresse_ip=adresse_ip,
    )
    return tricycle


def enregistrer_plein(
    tricycle: Tricycle, *, litres: float, cout: int, km: int | None = None, date=None, par=None
) -> PleinCarburant:
    """Enregistre un plein et met à jour le kilométrage courant (si fourni)."""
    if litres <= 0:
        raise ErreurValidation("Litres doit être positif.")
    plein = PleinCarburant.objects.create(
        tricycle=tricycle, date=date or aujourdhui(), litres=litres, cout=cout, km=km, par=par
    )
    if km and km > tricycle.km:
        tricycle.km = km
        tricycle.save(update_fields=["km", "modifie_le"])
    return plein


def enregistrer_maintenance(
    tricycle: Tricycle, *, type: str, cout: int, km: int | None = None,
    description: str = "", plan: PlanMaintenance | None = None, date=None,
) -> Maintenance:
    """Enregistre une maintenance réalisée ; remet le tricycle disponible."""
    op = Maintenance.objects.create(
        tricycle=tricycle, plan=plan, date=date or aujourdhui(), type=type,
        cout=cout, km=km, description=description,
    )
    maj = []
    if km and km > tricycle.km:
        tricycle.km = km
        maj.append("km")
    if tricycle.statut == StatutTricycle.MAINTENANCE:
        tricycle.statut = StatutTricycle.DISPONIBLE
        maj.append("statut")
    if maj:
        tricycle.save(update_fields=[*maj, "modifie_le"])
    return op


@transaction.atomic
def declarer_panne(
    tricycle: Tricycle, *, description: str, tournee: Tournee | None = None, acteur=None, adresse_ip=None
) -> dict:
    """Déclare une panne. En tournée : réaffecte un tricycle disponible, sinon reporte au dimanche.

    Retourne `{panne, mesure, cible}` où mesure ∈ {aucune, reaffectee, reportee}.
    """
    panne = Panne.objects.create(
        tricycle=tricycle, tournee=tournee, survenue_le=maintenant(), description=description
    )
    tricycle.statut = StatutTricycle.EN_PANNE
    tricycle.save(update_fields=["statut", "modifie_le"])

    mesure, cible = "aucune", None
    if tournee is not None and tournee.statut != StatutTournee.CLOTUREE:
        mesure, cible = _gerer_tournee_en_panne(tournee, tricycle, acteur=acteur, adresse_ip=adresse_ip)
    return {"panne": panne, "mesure": mesure, "cible": cible}


def _tricycle_de_secours(zone, date, exclu: Tricycle) -> Tricycle | None:
    """Un tricycle disponible, non affecté à une autre zone ce jour-là."""
    for t in Tricycle.objects.filter(actif=True, statut=StatutTricycle.DISPONIBLE).exclude(pk=exclu.pk):
        occupe = Tournee.objects.filter(tricycle=t, date=date).exclude(zone=zone).exists()
        if not occupe:
            return t
    return None


def _gerer_tournee_en_panne(tournee, tricycle, *, acteur, adresse_ip):
    secours = _tricycle_de_secours(tournee.zone, tournee.date, tricycle)
    if secours is not None:
        affecter_tricycle(tournee, secours, acteur=acteur, adresse_ip=adresse_ip)
        return "reaffectee", secours.code

    # Aucun secours : on reporte les arrêts non faits au prochain dimanche.
    dimanche = _prochain_dimanche(tournee.date)
    cible, _ = Tournee.objects.get_or_create(zone=tournee.zone, date=dimanche, numero_voyage=1)
    CollectePlanifiee.objects.filter(tournee=tournee, statut=StatutCollecte.PLANIFIEE).update(
        tournee=cible, date_effective=dimanche
    )
    return "reportee", dimanche.isoformat()


def resoudre_panne(panne: Panne) -> Panne:
    """Marque une panne résolue ; remet le tricycle disponible s'il était en panne."""
    panne.resolue = True
    panne.resolue_le = maintenant()
    panne.save(update_fields=["resolue", "resolue_le", "modifie_le"])
    if panne.tricycle.statut == StatutTricycle.EN_PANNE:
        panne.tricycle.statut = StatutTricycle.DISPONIBLE
        panne.tricycle.save(update_fields=["statut", "modifie_le"])
    return panne


def maintenances_dues(*, aujourd: dt.date | None = None, ville=None) -> list[dict]:
    """Plans de maintenance dont le seuil (km ou jours) est atteint (alerte de 7 h).

    `ville` restreint aux tricycles de cette ville (None = toutes, pour la tâche système).
    """
    auj = aujourd or aujourdhui()
    dues: list[dict] = []
    plans = PlanMaintenance.objects.filter(actif=True).select_related("tricycle")
    if ville is not None:
        plans = plans.filter(tricycle__ville=ville)
    for plan in plans:
        tricycle = plan.tricycle
        derniere = (
            Maintenance.objects.filter(tricycle=tricycle, plan=plan).order_by("-date").first()
        )
        km_depuis = tricycle.km - (derniere.km or 0 if derniere else 0)
        jours_depuis = (auj - derniere.date).days if derniere else None
        du_km = plan.seuil_km is not None and km_depuis >= plan.seuil_km
        du_jours = (
            plan.seuil_jours is not None
            and jours_depuis is not None
            and jours_depuis >= plan.seuil_jours
        )
        # Jamais entretenu + seuil en jours défini → dû d'office.
        du_jamais = derniere is None and plan.seuil_jours is not None
        if du_km or du_jours or du_jamais:
            dues.append({"plan": plan, "tricycle": tricycle, "km_depuis": km_depuis, "jours_depuis": jours_depuis})
    return dues
