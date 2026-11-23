"""Services de paiement.

Le paiement en espèces est **saisi par le superviseur** : on alloue un numéro de reçu
depuis la séquence PostgreSQL, on déclenche la souscription (abonnement + programme) et on
journalise (`paiement_especes`, §11). Le déclenchement par Mobile Money réel arrive à l'Étape 7.
"""

from __future__ import annotations

import datetime as dt

from django.db import connection, transaction
from django.utils import timezone

from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.comptes.models import Role
from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurAutorisation, ErreurConflit, ErreurValidation
from apps.integrations import registry
from apps.integrations.ports import StatutPaiement as StatutPasserelle
from apps.paiements.models import (
    SEQUENCE_RECU,
    EvenementWebhook,
    MoyenPaiement,
    OriginePaiement,
    Paiement,
    StatutPaiement,
)
from apps.paiements.references import nouvelle_reference
from apps.planification.services import souscrire
from apps.tarification.services import fiche_en_vigueur

#: Rôles autorisés à encaisser un paiement espèces (§4 : superviseur ; admin inclus).
_ROLES_ENCAISSEMENT = frozenset({Role.SUPERVISEUR, Role.ADMINISTRATEUR})


def prochain_numero_recu() -> int:
    """Alloue le prochain numéro de reçu depuis la séquence PostgreSQL.

    La séquence ne « rollback » pas : un numéro alloué dans une transaction annulée est
    perdu (trou), ce qui est le comportement attendu d'un compteur de reçus.
    """
    with connection.cursor() as cur:
        cur.execute("SELECT nextval(%s)", [SEQUENCE_RECU])
        return cur.fetchone()[0]


@transaction.atomic
def encaisser_especes(
    *,
    domicile,
    duree_mois: int = 1,
    encaisse_par,
    montant: int | None = None,
    date_paiement=None,
    acteur=None,
    adresse_ip: str | None = None,
):
    """Encaisse un paiement espèces et ouvre l'abonnement correspondant.

    - `encaisse_par` doit être superviseur (ou administrateur), sinon `ErreurAutorisation`.
    - Si `montant` est fourni, il doit **égaler le montant dû** (tarif figé × durée − remise),
      sinon `ErreurValidation` (garde-fou contre une saisie erronée).
    - `date_paiement` par défaut aujourd'hui (antidatable pour une simulation de pilote).

    Retourne `(paiement, abonnement, collectes)`.
    """
    acteur = acteur or encaisse_par
    if encaisse_par is None or getattr(encaisse_par, "role", None) not in _ROLES_ENCAISSEMENT:
        raise ErreurAutorisation("Seul un superviseur peut encaisser un paiement en espèces.")

    # Souscription d'abord : elle calcule le montant dû au tarif figé et crée le programme.
    abonnement, collectes = souscrire(
        domicile=domicile, duree_mois=duree_mois, date_paiement=date_paiement or aujourdhui()
    )
    du = abonnement.montant
    if montant is not None and montant != du:
        raise ErreurValidation(
            f"Montant encaissé ({montant} FCFA) différent du montant dû ({du} FCFA)."
        )

    numero = prochain_numero_recu()
    paiement = Paiement.objects.create(
        client=domicile.client,
        domicile=domicile,
        abonnement=abonnement,
        montant=du,
        duree_mois=duree_mois,
        moyen=MoyenPaiement.ESPECES,
        statut=StatutPaiement.CONFIRME,
        numero_recu=numero,
        encaisse_par=encaisse_par,
    )
    journaliser(
        acteur=acteur,
        action=Action.PAIEMENT_ESPECES,
        objet=paiement,
        apres={
            "numero_recu": paiement.recu,
            "montant": du,
            "duree_mois": duree_mois,
            "domicile": str(domicile.pk),
            "abonnement": str(abonnement.pk),
        },
        adresse_ip=adresse_ip,
    )
    return paiement, abonnement, collectes


# --- Mobile Money (CamPay) ---------------------------------------------------
def avoirs_disponibles(client) -> int:
    """Somme des avoirs non utilisés d'un client (crédits déduits du prochain paiement)."""
    return sum(a.montant for a in client.avoirs.filter(utilise=False))


def montant_du(domicile, duree_mois: int = 1, *, le: dt.date | None = None) -> int:
    """Montant à payer, **calculé côté serveur** (§5) : fiche × durée − remise − avoirs.

    Jamais négatif. Lève `ErreurValidation` sans tarif validé en vigueur.
    """
    from apps.abonnements.services import montant_theorique

    le = le or aujourdhui()
    fiche = fiche_en_vigueur(domicile, le=le)
    if fiche is None:
        raise ErreurValidation("Aucun tarif validé en vigueur pour ce domicile.")
    # Tarif fiche + remise multi-mois, puis déduction des avoirs du client.
    return max(0, montant_theorique(fiche, duree_mois) - avoirs_disponibles(domicile.client))


@transaction.atomic
def initier_paiement_mobile(
    *,
    domicile,
    duree_mois: int = 1,
    payeur: str,
    operateur: str,
    origine: str = OriginePaiement.BOUTON,
    acteur=None,
    adresse_ip: str | None = None,
):
    """Initie une collecte Mobile Money : crée le paiement **en attente** et appelle le port.

    Ne souscrit pas encore : la souscription a lieu au **crédit** (webhook/réconciliation),
    une seule fois. Retourne `(paiement, resultat_passerelle)`.
    """
    montant = montant_du(domicile, duree_mois)
    if montant <= 0:
        raise ErreurValidation("Montant dû nul (avoirs suffisants) — rien à encaisser.")

    paiement = Paiement.objects.create(
        client=domicile.client,
        domicile=domicile,
        montant=montant,
        duree_mois=duree_mois,
        moyen=MoyenPaiement.MOBILE_MONEY,
        statut=StatutPaiement.EN_ATTENTE,
        reference_interne=nouvelle_reference("PAY"),
        operateur=operateur,
        origine=origine,
        payeur=payeur,
        encaisse_par=acteur if origine == OriginePaiement.SUPERVISEUR else None,
    )

    resultat = registry.passerelle("paiement").collecter(
        reference=paiement.reference_interne,
        telephone=payeur,
        montant=montant,
        description=f"Abonnement {duree_mois} mois — {domicile.repere or domicile.client.nom}",
    )
    paiement.reference = resultat.reference_externe
    if resultat.statut == StatutPasserelle.ECHEC:
        paiement.statut = StatutPaiement.ECHOUE
    paiement.save(update_fields=["reference", "statut", "modifie_le"])
    return paiement, resultat


def _consommer_avoirs(client) -> None:
    """Marque les avoirs non utilisés du client comme consommés (déduits au paiement)."""
    client.avoirs.filter(utilise=False).update(utilise=True, utilise_le=timezone.now())


@transaction.atomic
def crediter_paiement(paiement: Paiement, *, montant_confirme: int, reference_externe: str = ""):
    """Crédite un paiement Mobile Money **exactement une fois** (invariant §7).

    - Idempotent : si le paiement est déjà confirmé, renvoie l'abonnement existant sans rien
      recréer (webhook/réconciliation rejoués ⇒ un seul abonnement).
    - Vérifie le **montant** : un écart lève `ErreurConflit` (« écart de montant ») sans créditer.
    - Un succès tardif (paiement précédemment « échoué/en attente ») est tout de même crédité.

    Retourne `(abonnement, cree)` — `cree=False` si l'appel était un doublon.
    """
    paiement = Paiement.objects.select_for_update().get(pk=paiement.pk)

    if paiement.statut == StatutPaiement.CONFIRME:
        return paiement.abonnement, False  # déjà crédité : no-op idempotent

    if montant_confirme != paiement.montant:
        raise ErreurConflit(
            f"Écart de montant : confirmé {montant_confirme} FCFA ≠ attendu {paiement.montant} FCFA."
        )

    abonnement, _collectes = souscrire(domicile=paiement.domicile, duree_mois=paiement.duree_mois)
    _consommer_avoirs(paiement.client)

    paiement.statut = StatutPaiement.CONFIRME
    paiement.abonnement = abonnement
    if reference_externe:
        paiement.reference = reference_externe
    paiement.save(update_fields=["statut", "abonnement", "reference", "modifie_le"])
    return abonnement, True


# --- Webhook & réconciliation ------------------------------------------------
def _alerter_superviseurs(evenement: str, contexte: dict) -> None:
    """Notifie les superviseurs actifs (best-effort : ignoré si aucun gabarit/adresse)."""
    from apps.comptes.models import Utilisateur
    from apps.notifications.services import notifier

    for sup in Utilisateur.objects.filter(role=Role.SUPERVISEUR, is_active=True):
        try:
            notifier(sup, evenement, contexte)
        except Exception:  # noqa: BLE001 — une alerte ne doit jamais casser le flux paiement
            pass


def enregistrer_evenement_webhook(
    *, fournisseur: str, identifiant: str, payload: dict, reference_interne: str = ""
):
    """Crée l'événement webhook (unique par fournisseur+identifiant). `cree=False` si doublon."""
    evenement, cree = EvenementWebhook.objects.get_or_create(
        fournisseur=fournisseur,
        identifiant=identifiant,
        defaults={"payload": payload, "reference": reference_interne},
    )
    return evenement, cree


def _paiement_pour_reference(reference_interne: str) -> Paiement | None:
    if not reference_interne:
        return None
    return Paiement.objects.filter(reference_interne=reference_interne).first()


def traiter_evenement(evenement: EvenementWebhook) -> str:
    """Relit le statut chez le fournisseur et crédite si réussi (webhook = simple signal).

    Marque l'événement traité et renvoie un code de résultat. On ne crédite jamais depuis le
    corps du webhook : on **re-vérifie** auprès du fournisseur (anti-rejeu et anti-falsification).
    """
    if evenement.traite:
        return "deja_traite"

    reference_interne = evenement.reference or str(evenement.payload.get("external_reference", ""))
    paiement = _paiement_pour_reference(reference_interne)
    if paiement is None:
        evenement.traite = True
        evenement.resultat = "paiement_introuvable"
        evenement.save(update_fields=["traite", "resultat", "modifie_le"])
        return "paiement_introuvable"

    resultat = _appliquer_statut_fournisseur(paiement)
    evenement.traite = True
    evenement.resultat = resultat
    evenement.paiement = paiement
    evenement.save(update_fields=["traite", "resultat", "paiement", "modifie_le"])
    return resultat


def _appliquer_statut_fournisseur(paiement: Paiement, *, alerte_si_tardif: bool = False) -> str:
    """Relit le statut fournisseur et applique (crédit / échec). Renvoie un code de résultat."""
    if not paiement.reference:
        return "sans_reference"

    releve = registry.passerelle("paiement").statut(reference=paiement.reference)
    if releve.statut == StatutPasserelle.REUSSI:
        try:
            _abo, cree = crediter_paiement(
                paiement, montant_confirme=releve.montant, reference_externe=paiement.reference
            )
        except ErreurConflit:
            _alerter_superviseurs(
                "paiement_ecart_montant",
                {"reference": paiement.reference_interne, "attendu": paiement.montant,
                 "confirme": releve.montant},
            )
            return "ecart_montant"
        if cree and alerte_si_tardif:
            _alerter_superviseurs(
                "paiement_succes_tardif", {"reference": paiement.reference_interne}
            )
        return "credite" if cree else "deja_credite"

    if releve.statut == StatutPasserelle.ECHEC:
        if paiement.statut != StatutPaiement.CONFIRME:
            paiement.statut = StatutPaiement.ECHOUE
            paiement.save(update_fields=["statut", "modifie_le"])
        return "echoue"

    return "en_attente"


def reconcilier_en_attente(*, limite_echec_minutes: int = 15, fenetre_heures: int = 24) -> dict:
    """Réconcilie les paiements Mobile Money récents (tâche 5 min, §7.4).

    - `en_attente` devenu réussi → crédité (avec alerte si au-delà de la limite = succès tardif) ;
    - `en_attente` au-delà de `limite_echec_minutes` et toujours non payé → marqué échoué ;
    - `echoue` récent devenu réussi chez l'opérateur → crédité (succès tardif + alerte).
    """
    maintenant = timezone.now()
    limite = maintenant - dt.timedelta(minutes=limite_echec_minutes)
    depuis = maintenant - dt.timedelta(hours=fenetre_heures)
    paiements = Paiement.objects.filter(
        moyen=MoyenPaiement.MOBILE_MONEY,
        statut__in=[StatutPaiement.EN_ATTENTE, StatutPaiement.ECHOUE],
        cree_le__gte=depuis,
    )
    compteur = {"credite": 0, "echoue": 0, "en_attente": 0, "ecart_montant": 0, "deja_credite": 0,
                "sans_reference": 0}
    for paiement in paiements:
        tardif = paiement.cree_le < limite
        resultat = _appliquer_statut_fournisseur(paiement, alerte_si_tardif=tardif)
        # Un paiement en attente trop vieux et toujours non payé bascule en échec.
        if resultat == "en_attente" and tardif and paiement.statut == StatutPaiement.EN_ATTENTE:
            paiement.statut = StatutPaiement.ECHOUE
            paiement.save(update_fields=["statut", "modifie_le"])
            resultat = "echoue"
        compteur[resultat] = compteur.get(resultat, 0) + 1
    return compteur


def ecarts_du_jour(jour: dt.date | None = None, *, ville=None) -> list[dict]:
    """Liste les écarts statut local ↔ fournisseur des paiements Mobile Money du jour.

    Lecture seule (aucune alerte) : utilisable par l'écran back-office d'écarts.
    `ville` restreint aux paiements de cette ville (None = toutes, pour la tâche système).
    """
    jour = jour or aujourdhui()
    paiements = Paiement.objects.filter(
        moyen=MoyenPaiement.MOBILE_MONEY, cree_le__date=jour
    ).exclude(reference="")
    if ville is not None:
        paiements = paiements.filter(client__ville=ville)
    passe = registry.passerelle("paiement")
    ecarts: list[dict] = []
    for paiement in paiements:
        releve = passe.statut(reference=paiement.reference)
        confirme_local = paiement.statut == StatutPaiement.CONFIRME
        reussi_fournisseur = releve.statut == StatutPasserelle.REUSSI
        if confirme_local != reussi_fournisseur:
            ecarts.append({
                "reference": paiement.reference_interne,
                "client": paiement.client.nom,
                "montant": paiement.montant,
                "local": paiement.get_statut_display(),
                "fournisseur": str(releve.statut),
            })
    return ecarts


def rapprochement_nocturne(*, jour: dt.date | None = None) -> list[dict]:
    """Rapprochement quotidien (3 h) : écarts du jour + alerte superviseur s'il y en a."""
    ecarts = ecarts_du_jour(jour)
    if ecarts:
        _alerter_superviseurs("rapprochement_ecarts", {"nombre": len(ecarts)})
    return ecarts
