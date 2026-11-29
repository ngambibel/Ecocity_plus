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
    PasserelleCode,
    PasserelleEmail,
    PasserellePaiement,
    PasserellePush,
    PasserelleSMS,
    ResultatEnvoi,
    ResultatPaiement,
    SoldeFournisseur,
    StatutPaiement,
)

logger = logging.getLogger("ecocity.integrations.simulateur")


class SimulateurPaiement(PasserellePaiement):
    """Paiement fictif **confirmable**, pour dérouler le flux de bout en bout en dev.

    `collecter` crée une transaction « en attente » ; `confirmer`/`echouer` (appelés par un
    endpoint dev ou un test) changent son statut ; `statut` le relit — exactement ce que fait
    la réconciliation face à CamPay. L'état est gardé en mémoire du processus (dev seulement).
    """

    #: Référence fournisseur simulée -> état, partagé au niveau de la classe.
    _etats: dict[str, dict] = {}

    def collecter(self, *, reference, telephone, montant, description) -> ResultatPaiement:
        montant = valider_fcfa(montant)
        if montant <= 0:
            return ResultatPaiement(reference=reference, statut=StatutPaiement.ECHEC, montant=montant)
        ref_externe = f"SIM-{uuid.uuid4().hex[:12]}"
        self._etats[ref_externe] = {
            "statut": StatutPaiement.EN_ATTENTE, "montant": montant, "reference": reference,
        }
        logger.info("Simulateur paiement: %s (%s) %s FCFA -> en attente", reference, ref_externe, montant)
        return ResultatPaiement(
            reference=reference, statut=StatutPaiement.EN_ATTENTE, montant=montant,
            reference_externe=ref_externe,
            brut={"telephone": telephone, "description": description, "simulateur": True},
        )

    def statut(self, *, reference) -> ResultatPaiement:
        etat = self._etats.get(reference)
        if etat is None:
            return ResultatPaiement(reference=reference, statut=StatutPaiement.EN_ATTENTE, montant=0)
        return ResultatPaiement(
            reference=etat["reference"], statut=etat["statut"], montant=etat["montant"],
            reference_externe=reference,
        )

    @classmethod
    def confirmer(cls, reference_externe: str, montant: int | None = None) -> None:
        """Marque une transaction simulée comme réussie (équivalent d'un paiement validé)."""
        etat = cls._etats.setdefault(reference_externe, {"reference": reference_externe, "montant": montant or 0})
        etat["statut"] = StatutPaiement.REUSSI
        if montant is not None:
            etat["montant"] = montant

    def verifier_webhook(self, *, corps, entetes) -> dict | None:
        # En dev, aucun JWT : on fait confiance au corps JSON tel quel.
        import json

        try:
            return json.loads(corps or b"{}")
        except (ValueError, TypeError):
            return None

    def lien_paiement(self, *, reference) -> str:
        return f"https://sim.ecocity.local/payer/{reference}"

    #: Solde fictif global (FCFA), modifiable en test ; large par défaut.
    _solde_disponible: int = 100_000_000

    def solde(self) -> SoldeFournisseur:
        return SoldeFournisseur(
            disponible=self._solde_disponible, total=self._solde_disponible, devise="XAF",
        )

    def decaisser(self, *, reference, telephone, montant, description) -> ResultatPaiement:
        montant = valider_fcfa(montant)
        if montant <= 0:
            return ResultatPaiement(reference=reference, statut=StatutPaiement.ECHEC, montant=montant)
        ref_externe = f"SIMW-{uuid.uuid4().hex[:12]}"
        self._etats[ref_externe] = {
            "statut": StatutPaiement.EN_ATTENTE, "montant": montant, "reference": reference,
        }
        logger.info("Simulateur décaissement: %s (%s) %s FCFA -> %s", reference, ref_externe, montant, telephone)
        return ResultatPaiement(
            reference=reference, statut=StatutPaiement.EN_ATTENTE, montant=montant,
            reference_externe=ref_externe,
            brut={"telephone": telephone, "description": description, "simulateur": True},
        )


class SimulateurSMS(PasserelleSMS):
    def envoyer(self, *, destinataire, texte) -> ResultatEnvoi:
        logger.info("Simulateur SMS -> %s : %s", destinataire, texte)
        return ResultatEnvoi(accepte=True, identifiant_externe=f"sms-{uuid.uuid4().hex[:8]}")


class SimulateurCode(PasserelleCode):
    def envoyer_code(self, *, destinataire, code) -> ResultatEnvoi:
        logger.info("Simulateur code -> %s : %s", destinataire, code)
        return ResultatEnvoi(accepte=True, identifiant_externe=f"code-{uuid.uuid4().hex[:8]}")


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
