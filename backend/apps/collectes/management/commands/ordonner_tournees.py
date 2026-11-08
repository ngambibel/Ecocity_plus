"""Ordonne les tournées d'un jour (ordre de passage v2). À planifier la veille à 20 h.

    python manage.py ordonner_tournees            # tournées de demain
    python manage.py ordonner_tournees --jour 2026-11-12
"""

from __future__ import annotations

import datetime as dt

from django.core.management.base import BaseCommand, CommandError

from apps.collectes.services import ordonner_tournees_du_jour


class Command(BaseCommand):
    help = "Calcule l'ordre de passage (v2) des tournées non clôturées d'un jour."

    def add_arguments(self, parser):
        parser.add_argument("--jour", help="Jour à ordonner (AAAA-MM-JJ). Défaut : demain.")

    def handle(self, *args, **options):
        jour = None
        if options.get("jour"):
            try:
                jour = dt.date.fromisoformat(options["jour"])
            except ValueError as exc:
                raise CommandError("--jour attend le format AAAA-MM-JJ.") from exc

        rapport = ordonner_tournees_du_jour(jour)
        if not rapport:
            self.stdout.write("Aucune tournée à ordonner.")
            return

        total_gain = 0
        for ligne in rapport:
            t = ligne["tournee"]
            total_gain += ligne["gain_m"]
            self.stdout.write(
                f"{t.zone.code} · {t.date:%d/%m} voyage {t.numero_voyage} — "
                f"{ligne['arrets']} arrêts, {ligne['longueur_m']} m "
                f"(gain {ligne['gain_m']} m vs plus proche voisin)"
            )
        self.stdout.write(
            self.style.SUCCESS(f"{len(rapport)} tournée(s) ordonnée(s) — gain total {total_gain} m.")
        )
