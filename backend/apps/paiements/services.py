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
    le = le or aujourdhui()
    fiche = fiche_en_vigueur(domicile, le=le)
    if fiche is None:
        raise ErreurValidation("Aucun tarif validé en vigueur pour ce domicile.")
    brut = fiche.montant_mensuel * duree_mois
    apres_remise = round(brut * (100 - fiche.remise_pct) / 100)
    return max(0, apres_remise - avoirs_disponibles(domicile.client))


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
