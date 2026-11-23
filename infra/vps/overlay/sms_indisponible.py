"""Tant qu'aucun fournisseur SMS n'est branche : refuse (le simulateur journaliserait les codes)."""
from apps.integrations.ports import PasserelleSMS, ResultatEnvoi


class SmsIndisponible(PasserelleSMS):
    def envoyer(self, *, destinataire, texte):
        return ResultatEnvoi(accepte=False, erreur="Aucun fournisseur SMS configure.")
