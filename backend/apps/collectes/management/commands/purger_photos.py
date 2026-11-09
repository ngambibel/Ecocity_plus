"""Purge les photos de preuve au-delà de la rétention (§9).

    python manage.py purger_photos                 # seuil = maintenant - RETENTION_PHOTOS_MOIS
    python manage.py purger_photos --mois 6
    python manage.py purger_photos --avant 2025-01-01
    python manage.py purger_photos --dry-run       # compte sans rien supprimer
"""

from __future__ import annotations

import datetime as dt

from dateutil.relativedelta import relativedelta
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.collectes.retention import purger_photos


class Command(BaseCommand):
    help = "Supprime les photos de preuve (passages, jauge) créées avant la rétention."

    def add_arguments(self, parser):
        parser.add_argument("--mois", type=int, help="Rétention en mois (défaut : réglage serveur).")
        parser.add_argument("--avant", help="Purger ce qui précède cette date (AAAA-MM-JJ).")
        parser.add_argument("--dry-run", action="store_true", help="Compter sans supprimer.")

    def handle(self, *args, **options):
        avant = None
        if options.get("avant"):
            try:
                jour = dt.date.fromisoformat(options["avant"])
            except ValueError as exc:
                raise CommandError("--avant attend le format AAAA-MM-JJ.") from exc
            avant = timezone.make_aware(dt.datetime.combine(jour, dt.time.min))
        elif options.get("mois") is not None:
            if options["mois"] < 0:
                raise CommandError("--mois doit être positif ou nul.")
            avant = timezone.now() - relativedelta(months=options["mois"])

        rapport = purger_photos(avant, dry_run=options["dry_run"])
        verbe = "À purger" if options["dry_run"] else "Purgé"
        self.stdout.write(
            self.style.SUCCESS(
                f"{verbe} (seuil {rapport['seuil'][:10]}) — "
                f"{rapport['passages']} passage(s), {rapport['prises']} prise(s), "
                f"{rapport['objets_supprimes']} objet(s) supprimé(s) du stockage."
            )
        )
