"""Passerelle utilisee tant que CamPay n'est pas configure : n'encaisse rien."""
from apps.core.exceptions import ErreurConflit
from apps.integrations.ports import PasserellePaiement, ResultatPaiement, StatutPaiement


class PaiementIndisponible(PasserellePaiement):
    def collecter(self, *, reference, telephone, montant, description):
        raise ErreurConflit("Le paiement Mobile Money n'est pas encore disponible.")

    def statut(self, *, reference):
        return ResultatPaiement(reference="", statut=StatutPaiement.EN_ATTENTE, montant=0,
                                reference_externe=reference, brut={})

    def verifier_webhook(self, *, corps, entetes):
        return None

    def lien_paiement(self, *, reference):
        return ""
