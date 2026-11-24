"""Services de planification : génération du programme, décisions de férié, absences.

La couche planification est au-dessus du référentiel et des abonnements ; c'est donc ici
que vivent les services qui créent et manipulent les collectes (jamais dans `clients`/`zones`).
"""

from __future__ import annotations

import datetime as dt

from django.db import transaction
from django.db.backends.postgresql.psycopg_any import DateRange

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.abonnements.services import creer_abonnement
from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.clients.models import Absence, StatutCycleVie
from apps.comptes.models import Role
from apps.core.dates import aujourdhui, maintenant
from apps.core.exceptions import ErreurConflit, ErreurMetier, ErreurValidation
from apps.planification.models import (
    CollectePlanifiee,
    StatutCollecte,
    StatutTournee,
    Tournee,
    TypeCollecte,
)
from apps.zones.models import DecisionFerie, JourFerie

_UN_JOUR = dt.timedelta(days=1)
#: Fenêtre maximale de recherche des jours de compensation après la fin de période.
_FENETRE_COMPENSATION = dt.timedelta(days=90)


def _tournee_pour(zone, date: dt.date) -> Tournee:
    tournee, _ = Tournee.objects.get_or_create(zone=zone, date=date, numero_voyage=1)
    return tournee


def _absences_actives(domicile, debut: dt.date, fin: dt.date):
    return list(
        domicile.absences.filter(annulee=False, fin__gte=debut, debut__lt=fin)
    )


def _jours_compensation(zone, apres: dt.date, nombre: int) -> list[dt.date]:
    """`nombre` prochains jours de collecte de la zone, strictement après `apres`."""
    dates: list[dt.date] = []
    jour = apres
    limite = apres + _FENETRE_COMPENSATION
    while len(dates) < nombre and jour < limite:
        if jour.weekday() in zone.jours:
            dates.append(jour)
        jour += _UN_JOUR
    return dates


@transaction.atomic
def generer_programme(abonnement: Abonnement) -> list[CollectePlanifiee]:
    """(Re)génère les collectes d'un abonnement sur sa période (scénario §5).

    Applique les jours de la zone, les décisions de jours fériés (maintenir / reporter /
    annuler) et exclut les absences ; ajoute des compensations en fin de période quand un
    jour est annulé/absent avec prolongation. Idempotent : efface d'abord les collectes
    encore modifiables de cet abonnement.
    """
    domicile = abonnement.domicile
    zone = domicile.zone
    # On ne touche jamais aux collectes déjà effectuées/manquées.
    abonnement.collectes.filter(
        statut__in=[StatutCollecte.PLANIFIEE, StatutCollecte.ANNULEE_FERIE, StatutCollecte.RETIREE_ABSENCE]
    ).delete()
    if zone is None:
        return []

    # Collectes conservées (effectuées/manquées) : on ne recrée pas leur date/type.
    preservees = {
        (c.date_effective, c.type) for c in abonnement.collectes.all()
    }

    debut, fin = abonnement.periode.lower, abonnement.periode.upper
    feries = {f.date: f for f in JourFerie.objects.filter(date__gte=debut, date__lt=fin)}
    absences = _absences_actives(domicile, debut, fin)

    a_compenser = 0
    par_cle: dict[tuple[dt.date, str], CollectePlanifiee] = {}

    def _ajouter(effective, initiale, type_, statut, cause=""):
        if (effective, type_) in preservees:
            return
        par_cle[(effective, type_)] = CollectePlanifiee(
            abonnement=abonnement, domicile=domicile,
            date_effective=effective, date_initiale=initiale, type=type_,
            statut=statut, cause=cause,
        )

    jour = debut
    while jour < fin:
        if jour.weekday() in zone.jours:
            absence = next((a for a in absences if a.couvre(jour)), None)
            ferie = feries.get(jour)
            if absence is not None:
                # La collecte est conservée mais retirée des tournées (visible à l'écran).
                if absence.prolonger:
                    a_compenser += 1
                _ajouter(jour, jour, TypeCollecte.NORMALE, StatutCollecte.RETIREE_ABSENCE, "absence")
            elif ferie and ferie.decision == DecisionFerie.ANNULER:
                if ferie.prolonger:
                    a_compenser += 1
                _ajouter(jour, jour, TypeCollecte.NORMALE, StatutCollecte.ANNULEE_FERIE, "ferie")
            elif ferie and ferie.decision == DecisionFerie.REPORTER:
                _ajouter(ferie.date_report, jour, TypeCollecte.NORMALE, StatutCollecte.PLANIFIEE, "ferie")
            else:
                _ajouter(jour, jour, TypeCollecte.NORMALE, StatutCollecte.PLANIFIEE, "ferie" if ferie else "")
        jour += _UN_JOUR

    for date_comp in _jours_compensation(zone, fin, a_compenser):
        _ajouter(date_comp, date_comp, TypeCollecte.COMPENSATION, StatutCollecte.PLANIFIEE, "compensation")

    objets = list(par_cle.values())
    for collecte in objets:
        if collecte.statut == StatutCollecte.PLANIFIEE:
            collecte.tournee = _tournee_pour(zone, collecte.date_effective)
    return CollectePlanifiee.objects.bulk_create(objets)


@transaction.atomic
def souscrire(*, domicile, duree_mois: int = 1, date_paiement: dt.date | None = None):
    """Paiement confirmé → crée l'abonnement, passe le domicile Actif, génère le programme.

    Retourne (abonnement, collectes). Le déclenchement par le paiement réel est câblé à l'Étape 7.
    """
    date_paiement = date_paiement or aujourdhui()
    abonnement = creer_abonnement(domicile=domicile, duree_mois=duree_mois, date_paiement=date_paiement)

    domicile.statut = StatutCycleVie.ACTIF
    if domicile.actif_depuis is None:
        domicile.actif_depuis = abonnement.periode.lower
    domicile.save(update_fields=["statut", "actif_depuis", "modifie_le"])

    # Tout domicile abonné doit avoir son QR (réabonnement par scan, confirmation de collecte).
    from apps.clients.services import assurer_qr

    assurer_qr(domicile)

    collectes = generer_programme(abonnement)
    _recompenser_parrain(abonnement)
    return abonnement, collectes


def _recompenser_parrain(abonnement) -> None:
    """Parrainage (§9) : un mois offert au parrain à la **première** souscription du filleul."""
    from apps.abonnements.models import Abonnement, Avoir

    client = abonnement.client
    premiere = Abonnement.objects.filter(client=client).count() == 1
    if client.parrain_id and premiere:
        Avoir.objects.create(
            client=client.parrain,
            montant=abonnement.tarif_mensuel,
            motif=f"Parrainage — {client.nom}",
        )


def _abonnements_couvrant(domicile, debut: dt.date, fin: dt.date):
    """Abonnements actifs du domicile dont la période recoupe [debut, fin]."""
    plage = DateRange(debut, fin + _UN_JOUR)  # bornes incluses -> fin+1 exclusif
    return Abonnement.objects.filter(
        domicile=domicile, statut=StatutAbonnement.ACTIF, periode__overlap=plage
    )


@transaction.atomic
def appliquer_decision_jour_ferie(ferie: JourFerie, *, acteur=None, adresse_ip=None) -> int:
    """Applique/rejoue une décision de jour férié (scénario §10, architecture §4).

    Rejouable sans effet de bord : on **régénère** chaque abonnement concerné depuis sa
    période (donc depuis les dates initiales), ce qui réapplique la nouvelle décision —
    passer de « reporter » à « annuler » puis « maintenir » donne toujours le bon résultat.
    Retourne le nombre d'abonnements replanifiés.
    """
    ferie.decide_par = acteur
    ferie.decide_le = maintenant()
    ferie.save(update_fields=["decide_par", "decide_le", "modifie_le"])

    abonnements = list(
        Abonnement.objects.filter(
            periode__contains=ferie.date, statut=StatutAbonnement.ACTIF
        )
    )
    for abonnement in abonnements:
        generer_programme(abonnement)

    journaliser(
        acteur=acteur, action=Action.DECISION_FERIE, objet=ferie,
        apres={"date": str(ferie.date), "decision": ferie.decision, "prolonger": ferie.prolonger},
        adresse_ip=adresse_ip,
    )
    return len(abonnements)


def _recompter_compensation(absence: Absence) -> int:
    """Nombre de jours de collecte retirés par l'absence (pour la prolongation)."""
    domicile = absence.domicile
    zone = domicile.zone
    if zone is None or not absence.prolonger:
        return 0
    n = 0
    jour = absence.debut
    while jour <= absence.fin:
        if jour.weekday() in zone.jours:
            n += 1
        jour += _UN_JOUR
    return n


@transaction.atomic
def appliquer_absence(absence: Absence, *, acteur=None, adresse_ip=None) -> int:
    """Enregistre/applique une absence : retire les collectes de la période et compense (§10).

    Comme pour les fériés, on régénère les abonnements concernés : `generer_programme`
    exclut déjà les jours d'absence et ajoute les compensations si `prolonger`. Passe le
    domicile en Absent si l'absence couvre aujourd'hui. Chaque saisie est journalisée.
    """
    absence.nb_collectes_compensees = _recompter_compensation(absence)
    absence.save(update_fields=["nb_collectes_compensees", "modifie_le"])

    abonnements = list(_abonnements_couvrant(absence.domicile, absence.debut, absence.fin))
    for abonnement in abonnements:
        generer_programme(abonnement)

    if not absence.annulee and absence.couvre(aujourdhui()):
        absence.domicile.statut = StatutCycleVie.ABSENT
        absence.domicile.save(update_fields=["statut", "modifie_le"])

    journaliser(
        acteur=acteur or absence.saisie_par, action=Action.ABSENCE, objet=absence,
        apres={
            "debut": str(absence.debut), "fin": str(absence.fin),
            "prolonger": absence.prolonger, "compensees": absence.nb_collectes_compensees,
        },
        adresse_ip=adresse_ip,
    )
    return len(abonnements)


@transaction.atomic
def annuler_absence(absence: Absence, *, acteur=None, adresse_ip=None) -> int:
    """Annule une absence : restaure les collectes encore futures et le statut du domicile."""
    absence.annulee = True
    absence.nb_collectes_compensees = 0
    absence.save(update_fields=["annulee", "nb_collectes_compensees", "modifie_le"])

    abonnements = list(_abonnements_couvrant(absence.domicile, absence.debut, absence.fin))
    for abonnement in abonnements:
        generer_programme(abonnement)

    domicile = absence.domicile
    if domicile.statut == StatutCycleVie.ABSENT and not domicile.absences.filter(
        annulee=False, debut__lte=aujourdhui(), fin__gte=aujourdhui()
    ).exists():
        domicile.statut = StatutCycleVie.ACTIF
        domicile.save(update_fields=["statut", "modifie_le"])

    journaliser(
        acteur=acteur or absence.saisie_par, action=Action.ABSENCE, objet=absence,
        apres={"annulee": True}, adresse_ip=adresse_ip,
    )
    return len(abonnements)


# --- Affectation du collecteur et charge d'une tournée (écrans superviseur, §4) -------------

#: Statuts qui comptent comme un vrai arrêt du jour (pour la charge d'une tournée) : les
#: collectes annulées (férié) ou retirées (absence) ne sont pas prises en charge ce jour-là.
STATUTS_ARRET_ACTIF = (
    StatutCollecte.PLANIFIEE,
    StatutCollecte.EFFECTUEE,
    StatutCollecte.MANQUEE,
)


def arrets_actifs(tournee: Tournee) -> int:
    """Nombre d'arrêts réels de la tournée (hors collectes annulées/retirées)."""
    return tournee.collectes.filter(statut__in=STATUTS_ARRET_ACTIF).count()


def capacite_depassee(n_arrets: int, capacite_cible: int) -> bool:
    """Vrai si la charge dépasse la capacité cible de la zone (0 = non renseignée)."""
    return bool(capacite_cible) and n_arrets > capacite_cible


@transaction.atomic
def affecter_collecteur(tournee: Tournee, collecteur, *, acteur=None, adresse_ip=None) -> Tournee:
    """Affecte un collecteur à une tournée (écran superviseur, §4).

    Garde-fous : seul un **collecteur actif** est affectable, pas sur une tournée **clôturée**,
    et un même collecteur ne peut pas être sur **deux zones différentes le même jour** (les
    voyages multiples d'une même zone/jour restent permis). Journalisé (`reaffectation`, §11).
    """
    if tournee.statut == StatutTournee.CLOTUREE:
        raise ErreurConflit("Tournée clôturée : affectation impossible.")
    if collecteur.role != Role.COLLECTEUR:
        raise ErreurValidation("Seul un collecteur peut être affecté à une tournée.")
    if not collecteur.is_active:
        raise ErreurValidation("Ce collecteur est désactivé.")
    conflit = (
        Tournee.objects.filter(collecteur=collecteur, date=tournee.date)
        .exclude(pk=tournee.pk)
        .exclude(zone=tournee.zone)
        .exclude(statut=StatutTournee.CLOTUREE)
        .exists()
    )
    if conflit:
        raise ErreurConflit("Ce collecteur a déjà une tournée dans une autre zone ce jour-là.")

    avant = {"collecteur": str(tournee.collecteur_id) if tournee.collecteur_id else None}
    tournee.collecteur = collecteur
    tournee.save(update_fields=["collecteur", "modifie_le"])
    journaliser(
        acteur=acteur, action=Action.REAFFECTATION, objet=tournee,
        avant=avant,
        apres={"collecteur": str(collecteur.pk), "zone": tournee.zone.code, "date": str(tournee.date)},
        adresse_ip=adresse_ip,
    )
    _reprendre_tricycle_attitre(tournee, collecteur, acteur=acteur, adresse_ip=adresse_ip)
    return tournee


def _reprendre_tricycle_attitre(tournee, collecteur, *, acteur=None, adresse_ip=None) -> None:
    """Reprend le tricycle attitré du collecteur comme engin par défaut de la tournée.

    Sans effet si la tournée a déjà un tricycle, si le collecteur n'a pas de tricycle attitré,
    ou si cet engin n'est pas affectable (indisponible, déjà pris ailleurs ce jour-là) : dans
    tous ces cas l'affectation du collecteur reste valide, le superviseur choisira l'engin.
    """
    from apps.flotte.services import affecter_tricycle

    if tournee.tricycle_id is not None:
        return
    attitre = collecteur.tricycles_attitres.filter(actif=True).first()
    if attitre is None:
        return
    try:
        affecter_tricycle(tournee, attitre, acteur=acteur, adresse_ip=adresse_ip)
    except ErreurMetier:
        pass  # engin indisponible ou déjà pris : on laisse la tournée sans tricycle


@transaction.atomic
def retirer_collecteur(tournee: Tournee, *, acteur=None, adresse_ip=None) -> Tournee:
    """Retire l'affectation d'une tournée (laisse la tournée « non affectée »)."""
    if tournee.collecteur_id is None:
        return tournee
    avant = {"collecteur": str(tournee.collecteur_id)}
    tournee.collecteur = None
    tournee.save(update_fields=["collecteur", "modifie_le"])
    journaliser(
        acteur=acteur, action=Action.REAFFECTATION, objet=tournee,
        avant=avant, apres={"collecteur": None, "zone": tournee.zone.code, "date": str(tournee.date)},
        adresse_ip=adresse_ip,
    )
    return tournee
