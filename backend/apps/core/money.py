"""Argent : le FCFA n'a pas de centimes (architecture §2).

Règle absolue : tout montant est un **entier** de francs CFA, stocké en
`BigIntegerField`, jamais un flottant. Ce module centralise la validation et
le formatage pour affichage.
"""

from django.core.validators import MinValueValidator
from django.db import models

from apps.core.exceptions import ErreurValidation

#: Validateur réutilisable : un montant FCFA est ≥ 0.
montant_positif = MinValueValidator(0, message="Le montant FCFA ne peut pas être négatif.")

#: Espace fine insécable (U+202F) : séparateur de milliers/devise de la typographie française.
ESPACE_FINE = " "


class MontantFCFAField(models.BigIntegerField):
    """`BigIntegerField` dédié aux montants en FCFA (entiers, ≥ 0 par défaut).

    Explicite l'intention dans les modèles et attache le validateur de positivité.
    Passer `autorise_negatif=True` pour les écritures de correction/avoir.
    """

    def __init__(self, *args, autorise_negatif: bool = False, **kwargs):
        self.autorise_negatif = autorise_negatif
        super().__init__(*args, **kwargs)
        if not autorise_negatif:
            self.validators.append(montant_positif)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.autorise_negatif:
            kwargs["autorise_negatif"] = True
        return name, path, args, kwargs


def valider_fcfa(valeur: object) -> int:
    """Retourne `valeur` en entier FCFA, ou lève `ErreurValidation`.

    Refuse les flottants non entiers (ex. 1500.5) : un centime de FCFA n'existe pas.
    """
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise ErreurValidation("Un montant FCFA doit être un nombre entier.")
    if isinstance(valeur, float) and not valeur.is_integer():
        raise ErreurValidation("Le FCFA n'a pas de centimes : montant entier attendu.")
    return int(valeur)


def formater_fcfa(montant: int) -> str:
    """Formate un entier FCFA pour affichage : `1500` → `1 500 FCFA` (espace fine U+202F)."""
    montant = valider_fcfa(montant)
    corps = f"{abs(montant):,}".replace(",", ESPACE_FINE)
    signe = "-" if montant < 0 else ""
    return f"{signe}{corps}{ESPACE_FINE}FCFA"
