"""Simulateurs de développement : aucun fournisseur réel, aucun argent réel (§9).

Utilisés en dev et en test ; les adaptateurs réels (CamPay, Anymail, FCM) sont câblés
à partir de l'Étape 7 et branchés via `settings.INTEGRATIONS`.
"""

from __future__ import annotations

import logging
import math
import uuid

from apps.core.money import valider_fcfa
from apps.integrations.ports import (
    CalculItineraire,
    PasserelleEmail,
    PasserellePaiement,
    PasserellePush,
    PasserelleSMS,
    ResultatEnvoi,
    ResultatPaiement,
    StatutPaiement,
)

logger = logging.getLogger("ecocity.integrations.simulateur")


class SimulateurPaiement(PasserellePaiement):
    """Paiement fictif : la collecte reste « en attente », à confirmer via le webhook simulé.

    Un montant ≤ 0 est refusé (échec) ; sinon la transaction est acceptée en attente,
    comme une vraie initiation Mobile Money.
    """

    def collecter(self, *, reference, telephone, montant, description) -> ResultatPaiement:
        montant = valider_fcfa(montant)
        statut = StatutPaiement.EN_ATTENTE if montant > 0 else StatutPaiement.ECHEC
        logger.info("Simulateur paiement: %s %s FCFA -> %s", reference, montant, statut)
        return ResultatPaiement(
            reference=reference,
            statut=statut,
            montant=montant,
            reference_externe=f"SIM-{uuid.uuid4().hex[:12]}",
            brut={"telephone": telephone, "description": description, "simulateur": True},
        )

    def statut(self, *, reference) -> ResultatPaiement:
        return ResultatPaiement(reference=reference, statut=StatutPaiement.EN_ATTENTE, montant=0)


class SimulateurSMS(PasserelleSMS):
    def envoyer(self, *, destinataire, texte) -> ResultatEnvoi:
        logger.info("Simulateur SMS -> %s : %s", destinataire, texte)
        return ResultatEnvoi(accepte=True, identifiant_externe=f"sms-{uuid.uuid4().hex[:8]}")


class SimulateurEmail(PasserelleEmail):
    def envoyer(self, *, destinataire, sujet, corps) -> ResultatEnvoi:
        logger.info("Simulateur e-mail -> %s : %s", destinataire, sujet)
        return ResultatEnvoi(accepte=True, identifiant_externe=f"mail-{uuid.uuid4().hex[:8]}")


class SimulateurPush(PasserellePush):
    def envoyer(self, *, jeton_fcm, titre, corps, donnees=None) -> ResultatEnvoi:
        if not jeton_fcm:
            return ResultatEnvoi(accepte=False, erreur="jeton FCM manquant")
        logger.info("Simulateur push -> %s : %s", jeton_fcm, titre)
        return ResultatEnvoi(accepte=True, identifiant_externe=f"push-{uuid.uuid4().hex[:8]}")


class ItinerairePlusProcheVoisin(CalculItineraire):
    """Heuristique « plus proche voisin » depuis le dépôt (§4, version 1).

    Distances euclidiennes sur (lon, lat) : suffisant pour ordonner des arrêts voisins
    dans une même zone ; OR-Tools viendra en version 2.
    """

    def ordonner(self, *, depart, arrets) -> list[int]:
        restants = list(range(len(arrets)))
        ordre: list[int] = []
        courant = depart
        while restants:
            i = min(restants, key=lambda k: math.dist(courant, arrets[k]))
            ordre.append(i)
            courant = arrets[i]
            restants.remove(i)
        return ordre
