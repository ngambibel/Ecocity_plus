"""Tests de l'ordre de passage v2 (plus proche voisin + 2-opt, distance haversine)."""

import random

from apps.integrations.itineraire import (
    ItineraireDeuxOpt,
    deux_opt,
    haversine,
    longueur_itineraire,
    ordonner,
    plus_proche_voisin,
)
from apps.integrations.registry import passerelle, reinitialiser_cache


def test_haversine_zero_symetrique_et_echelle():
    assert haversine((0.0, 0.0), (0.0, 0.0)) == 0.0
    assert haversine((9.70, 4.05), (9.71, 4.06)) == haversine((9.71, 4.06), (9.70, 4.05))
    # ~111 km par degré de latitude à l'équateur.
    assert abs(haversine((0.0, 0.0), (0.0, 1.0)) - 111_195) < 500


def test_deux_opt_defait_un_croisement():
    depot = (0.0, 0.0)
    arrets = [(0.00, 0.01), (0.01, 0.01), (0.01, 0.00)]
    seed = [1, 0, 2]  # trajet qui se croise
    ameliore = deux_opt(depot, arrets, seed)

    long_seed = longueur_itineraire(depot, arrets, seed)
    long_ameliore = longueur_itineraire(depot, arrets, ameliore)
    optimum = longueur_itineraire(depot, arrets, [0, 1, 2])
    assert long_ameliore < long_seed
    assert abs(long_ameliore - optimum) < 1e-6


def test_deux_opt_jamais_pire_que_plus_proche_voisin():
    rng = random.Random(42)
    depot = (9.70, 4.05)
    for _ in range(20):
        arrets = [(9.70 + rng.uniform(0, 0.05), 4.05 + rng.uniform(0, 0.05)) for _ in range(8)]
        nn = plus_proche_voisin(depot, arrets)
        v2 = deux_opt(depot, arrets, nn)
        assert longueur_itineraire(depot, arrets, v2) <= longueur_itineraire(depot, arrets, nn) + 1e-9
        assert sorted(v2) == list(range(len(arrets)))  # permutation valide


def test_ordonner_deterministe():
    depot = (9.70, 4.05)
    arrets = [(9.71, 4.06), (9.70, 4.055), (9.705, 4.05), (9.715, 4.052)]
    assert ordonner(depot, arrets) == ordonner(depot, arrets)


def test_ordonner_cas_limites():
    depot = (9.70, 4.05)
    assert ordonner(depot, []) == []
    assert ordonner(depot, [(9.71, 4.06)]) == [0]
    assert sorted(ordonner(depot, [(9.71, 4.06), (9.70, 4.055)])) == [0, 1]


def test_adaptateur_cable_par_defaut():
    reinitialiser_cache()
    try:
        assert isinstance(passerelle("itineraire"), ItineraireDeuxOpt)
    finally:
        reinitialiser_cache()
