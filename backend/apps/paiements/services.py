"""Services de paiement.

Le paiement en espèces est **saisi par le superviseur** : on alloue un numéro de reçu
depuis la séquence PostgreSQL, on déclenche la souscription (abonnement + programme) et on
journalise (`paiement_especes`, §11). Le déclenchement par Mobile Money réel arrive à l'Étape 7.
"""

from __future__ import annotations

from django.db import connection, transaction

from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.comptes.models import Role
from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurAutorisation, ErreurValidation
from apps.paiements.models import SEQUENCE_RECU, MoyenPaiement, Paiement, StatutPaiement
from apps.planification.services import souscrire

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
