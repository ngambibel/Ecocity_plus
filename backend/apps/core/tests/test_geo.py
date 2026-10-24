"""Tests de la distance géodésique (géorepérage)."""

from apps.core.geo import distance_m


def test_distance_nulle():
    assert distance_m(9.70, 4.05, 9.70, 4.05) == 0


def test_un_degre_de_latitude_vaut_environ_111km():
    d = distance_m(9.70, 4.05, 9.70, 5.05)
    assert 110_000 < d < 112_000


def test_petite_distance_metres():
    # ~0.0003° de longitude à l'équateur ≈ 33 m ; on vérifie l'ordre de grandeur < 50 m.
    d = distance_m(9.7000, 4.0500, 9.7003, 4.0500)
    assert 25 < d < 40
