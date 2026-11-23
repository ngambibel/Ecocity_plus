"""Téléphone perdu : efface la 2FA d'un gérant (nouvel enrôlement à la prochaine connexion)."""

from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.comptes.models import Utilisateur


class Command(BaseCommand):
    help = "Réinitialise la 2FA d'un gérant : reinitialiser_2fa +2376XXXXXXXX"

    def add_arguments(self, parser):
        parser.add_argument("telephone")

    def handle(self, *args, **options):
        u = Utilisateur.objects.filter(telephone=options["telephone"]).first()
        if u is None:
            raise CommandError("Compte introuvable.")
        n, _ = TOTPDevice.objects.filter(user=u).delete()
        self.stdout.write(f"{n} appareil(s) supprimé(s).")
