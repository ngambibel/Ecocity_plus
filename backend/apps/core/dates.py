"""Utilitaires de dates ancrés sur le fuseau de Douala (architecture §2).

Les collectes sont des `DateField` (un jour calendaire), mais « aujourd'hui »
dépend du fuseau : à 00 h 30 UTC on est encore la veille à Douala (UTC+1).
Ces helpers évitent de recalculer le fuseau partout dans le métier.
"""

import datetime as dt
from zoneinfo import ZoneInfo

from django.utils import timezone

#: Fuseau d'exploitation (Afrique/Douala, UTC+1, sans heure d'été).
FUSEAU_DOUALA = ZoneInfo("Africa/Douala")

#: 0 = lundi … 6 = dimanche — convention des jours de collecte des zones (architecture §2).
LUNDI, MARDI, MERCREDI, JEUDI, VENDREDI, SAMEDI, DIMANCHE = range(7)


def maintenant() -> dt.datetime:
    """Instant courant, conscient du fuseau (UTC en stockage)."""
    return timezone.now()


def aujourdhui() -> dt.date:
    """Date du jour **à Douala** (et non en UTC)."""
    return timezone.localtime(timezone.now(), FUSEAU_DOUALA).date()


def jour_semaine(jour: dt.date) -> int:
    """Indice du jour de la semaine (0 = lundi), cohérent avec les zones."""
    return jour.weekday()
