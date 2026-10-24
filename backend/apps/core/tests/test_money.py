"""Tests du socle argent : FCFA = entiers, pas de centimes."""

import pytest

from apps.core.exceptions import ErreurValidation
from apps.core.money import formater_fcfa, valider_fcfa


@pytest.mark.parametrize(
    ("entree", "attendu"),
    [(0, 0), (1500, 1500), (3000.0, 3000), (-200, -200)],
)
def test_valider_fcfa_accepte_les_entiers(entree, attendu):
    assert valider_fcfa(entree) == attendu


@pytest.mark.parametrize("entree", [1500.5, "1500", None, True, object()])
def test_valider_fcfa_refuse_les_non_entiers(entree):
    with pytest.raises(ErreurValidation):
        valider_fcfa(entree)


_E = " "  # espace fine insécable (séparateur FCFA)


@pytest.mark.parametrize(
    ("montant", "attendu"),
    [
        (0, f"0{_E}FCFA"),
        (1500, f"1{_E}500{_E}FCFA"),
        (1234567, f"1{_E}234{_E}567{_E}FCFA"),
        (-200, f"-200{_E}FCFA"),
    ],
)
def test_formater_fcfa(montant, attendu):
    assert formater_fcfa(montant) == attendu
