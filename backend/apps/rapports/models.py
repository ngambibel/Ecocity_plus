"""Tables d'agrégats (faits) pour les rapports & tableaux de bord (plan Étape 8).

Remplies chaque nuit (2 h) par `services.calculer_faits_*`. Conventions figées :
- **revenu reconnu par collecte** = montant de l'abonnement ÷ collectes réelles de la période ;
- **imputation** des charges par tournée : carburant + maintenance + amortissement + salaire.
Les montants (revenu, coûts) sont des entiers FCFA ≥ 0 ; la **marge** peut être négative
(BigInteger signé).
"""

from django.db import models

from apps.core.models import ModeleBase
from apps.core.money import MontantFCFAField


class FaitTourneeJour(ModeleBase):
    """Agrégat d'une tournée (grain le plus fin)."""

    tournee = models.OneToOneField(
        "planification.Tournee", on_delete=models.CASCADE, related_name="fait"
    )
    date = models.DateField(db_index=True)
    zone = models.ForeignKey("zones.Zone", on_delete=models.CASCADE, related_name="faits_tournee")
    collecteur = models.ForeignKey(
        "comptes.Utilisateur", on_delete=models.SET_NULL, null=True, blank=True, related_name="faits_tournee"
    )
    tricycle = models.ForeignKey(
        "flotte.Tricycle", on_delete=models.SET_NULL, null=True, blank=True, related_name="faits_tournee"
    )
    n_effectuees = models.PositiveIntegerField(default=0)
    n_manquees = models.PositiveIntegerField(default=0)
    km = models.PositiveIntegerField(default=0)
    revenu = MontantFCFAField(default=0)
    cout_carburant = MontantFCFAField(default=0)
    cout_maintenance = MontantFCFAField(default=0)
    cout_amortissement = MontantFCFAField(default=0)
    cout_salaire = MontantFCFAField(default=0)
    cout_total = MontantFCFAField(default=0)
    marge = models.BigIntegerField(default=0)

    class Meta:
        verbose_name = "fait tournée/jour"
        verbose_name_plural = "faits tournée/jour"
        ordering = ["-date"]


class FaitZoneJour(ModeleBase):
    zone = models.ForeignKey("zones.Zone", on_delete=models.CASCADE, related_name="faits_zone_jour")
    date = models.DateField(db_index=True)
    n_tournees = models.PositiveIntegerField(default=0)
    n_effectuees = models.PositiveIntegerField(default=0)
    n_manquees = models.PositiveIntegerField(default=0)
    revenu = MontantFCFAField(default=0)
    cout_total = MontantFCFAField(default=0)
    marge = models.BigIntegerField(default=0)

    class Meta:
        verbose_name = "fait zone/jour"
        verbose_name_plural = "faits zone/jour"
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["zone", "date"], name="fait_zone_jour_unique")]


class FaitZoneMois(ModeleBase):
    zone = models.ForeignKey("zones.Zone", on_delete=models.CASCADE, related_name="faits_zone_mois")
    annee = models.PositiveSmallIntegerField()
    mois = models.PositiveSmallIntegerField()
    n_effectuees = models.PositiveIntegerField(default=0)
    n_manquees = models.PositiveIntegerField(default=0)
    revenu = MontantFCFAField(default=0)
    cout_total = MontantFCFAField(default=0)
    marge = models.BigIntegerField(default=0)

    class Meta:
        verbose_name = "fait zone/mois"
        verbose_name_plural = "faits zone/mois"
        ordering = ["-annee", "-mois"]
        constraints = [models.UniqueConstraint(fields=["zone", "annee", "mois"], name="fait_zone_mois_unique")]


class FaitCollecteurMois(ModeleBase):
    collecteur = models.ForeignKey("comptes.Utilisateur", on_delete=models.CASCADE, related_name="faits_mois")
    annee = models.PositiveSmallIntegerField()
    mois = models.PositiveSmallIntegerField()
    n_effectuees = models.PositiveIntegerField(default=0)
    n_manquees = models.PositiveIntegerField(default=0)
    revenu = MontantFCFAField(default=0)

    class Meta:
        verbose_name = "fait collecteur/mois"
        verbose_name_plural = "faits collecteur/mois"
        ordering = ["-annee", "-mois"]
        constraints = [
            models.UniqueConstraint(fields=["collecteur", "annee", "mois"], name="fait_collecteur_mois_unique")
        ]


class FaitTricycleMois(ModeleBase):
    tricycle = models.ForeignKey("flotte.Tricycle", on_delete=models.CASCADE, related_name="faits_mois")
    annee = models.PositiveSmallIntegerField()
    mois = models.PositiveSmallIntegerField()
    km = models.PositiveIntegerField(default=0)
    litres = models.FloatField(default=0.0)
    cout_carburant = MontantFCFAField(default=0)
    cout_maintenance = MontantFCFAField(default=0)

    class Meta:
        verbose_name = "fait tricycle/mois"
        verbose_name_plural = "faits tricycle/mois"
        ordering = ["-annee", "-mois"]
        constraints = [
            models.UniqueConstraint(fields=["tricycle", "annee", "mois"], name="fait_tricycle_mois_unique")
        ]

    @property
    def cout_par_km(self) -> float:
        total = self.cout_carburant + self.cout_maintenance
        return round(total / self.km, 1) if self.km else 0.0

    @property
    def conso_100(self) -> float:
        return round(100 * self.litres / self.km, 2) if self.km else 0.0
