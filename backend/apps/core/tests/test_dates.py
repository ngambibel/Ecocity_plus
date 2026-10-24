"""Tests des utilitaires de dates ancrés sur Douala (UTC+1)."""

import datetime as dt

import time_machine

from apps.core.dates import FUSEAU_DOUALA, aujourdhui, jour_semaine


@time_machine.travel("2026-10-24T00:30:00+00:00")
def test_aujourdhui_suit_le_fuseau_de_douala():
    """À 00 h 30 UTC on est déjà le 24 à Douala (UTC+1), pas la veille."""
    assert aujourdhui() == dt.date(2026, 10, 24)
    assert FUSEAU_DOUALA.key == "Africa/Douala"


def test_jour_semaine_convention_lundi_zero():
    assert jour_semaine(dt.date(2026, 10, 26)) == 0  # un lundi
    assert jour_semaine(dt.date(2026, 10, 25)) == 6  # un dimanche
