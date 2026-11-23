"""Mise en service WhatsApp :  whatsapp creer-modele  |  whatsapp tester +2376XXXXXXXX"""

from django.core.management.base import BaseCommand, CommandError

from apps.integrations.adaptateurs.whatsapp import AdaptateurWhatsApp


class Command(BaseCommand):
    help = "Crée le modèle WhatsApp ou envoie un code de test (123456)."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["creer-modele", "tester"])
        parser.add_argument("telephone", nargs="?")

    def handle(self, *args, **o):
        a = AdaptateurWhatsApp()
        if o["action"] == "creer-modele":
            r = a.creer_modele()
        elif not o["telephone"]:
            raise CommandError("Numéro requis.")
        else:
            r = a.envoyer_code(destinataire=o["telephone"], code="123456")
        if not r.accepte:
            raise CommandError(r.erreur)
        self.stdout.write(f"OK {r.identifiant_externe or r.brut}")
