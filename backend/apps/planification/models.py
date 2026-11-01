"""Planification : tournées du jour et collectes planifiées (architecture §2, §4).

- `Tournee` : zone + date + numéro de voyage ; le tricycle et le collecteur sont affectés
  plus tard (Étape 5/8), d'où des champs nullables.
- `CollectePlanifiee` : chaque collecte garde sa **date initiale** (origine) et sa
  **date effective** (après décision de jour férié). Le service repart toujours de la date
  initiale pour rejouer une décision sans effet de bord.
"""

from django.conf import settings
from django.db import models

from apps.core.models import ModeleBase


class StatutTournee(models.TextChoices):
    PLANIFIEE = "planifiee", "Planifiée"
    EN_COURS = "en_cours", "En cours"
    CLOTUREE = "cloturee", "Clôturée"


class Tournee(ModeleBase):
    """Tournée d'un jour pour une zone (créée automatiquement à la génération)."""

    zone = models.ForeignKey("zones.Zone", on_delete=models.PROTECT, related_name="tournees")
    date = models.DateField("date")
    numero_voyage = models.PositiveSmallIntegerField("numéro de voyage", default=1)
    collecteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="tournees",
    )
    tricycle = models.ForeignKey(
        "flotte.Tricycle", on_delete=models.SET_NULL, null=True, blank=True, related_name="tournees"
    )
    statut = models.CharField(max_length=10, choices=StatutTournee.choices, default=StatutTournee.PLANIFIEE)
    ordre_calcule_le = models.DateTimeField("ordre calculé le", null=True, blank=True)

    class Meta:
        verbose_name = "tournée"
        ordering = ["-date", "zone__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["zone", "date", "numero_voyage"], name="tournee_unique_zone_date_voyage"
            )
        ]

    def __str__(self) -> str:
        return f"{self.zone.code} · {self.date:%d/%m/%Y} (voyage {self.numero_voyage})"


class TypeCollecte(models.TextChoices):
    NORMALE = "normale", "Normale"
    RATTRAPAGE = "rattrapage", "Rattrapage"
    COMPENSATION = "compensation", "Compensation"


class StatutCollecte(models.TextChoices):
    PLANIFIEE = "planifiee", "Planifiée"
    ANNULEE_FERIE = "annulee_ferie", "Annulée (férié)"
    RETIREE_ABSENCE = "retiree_absence", "Retirée (absence)"
    EFFECTUEE = "effectuee", "Effectuée"
    MANQUEE = "manquee", "Manquée"


#: Statuts qu'une décision (férié) ou une absence peut encore modifier.
MODIFIABLES = (StatutCollecte.PLANIFIEE, StatutCollecte.ANNULEE_FERIE, StatutCollecte.RETIREE_ABSENCE)


class CollectePlanifiee(ModeleBase):
    """Une collecte planifiée, rattachée à un abonnement et à une tournée."""

    abonnement = models.ForeignKey("abonnements.Abonnement", on_delete=models.CASCADE, related_name="collectes")
    domicile = models.ForeignKey("clients.Domicile", on_delete=models.PROTECT, related_name="collectes")
    tournee = models.ForeignKey(
        Tournee, on_delete=models.SET_NULL, null=True, blank=True, related_name="collectes"
    )
    date_effective = models.DateField("date effective", db_index=True)
    date_initiale = models.DateField("date initiale", db_index=True)
    ordre = models.PositiveIntegerField("ordre de passage", default=0)
    type = models.CharField(max_length=12, choices=TypeCollecte.choices, default=TypeCollecte.NORMALE)
    statut = models.CharField(max_length=16, choices=StatutCollecte.choices, default=StatutCollecte.PLANIFIEE)
    cause = models.CharField("cause", max_length=20, blank=True)  # ferie / absence

    class Meta:
        verbose_name = "collecte planifiée"
        verbose_name_plural = "collectes planifiées"
        ordering = ["date_effective", "ordre"]
        constraints = [
            models.UniqueConstraint(
                fields=["abonnement", "date_effective", "type"],
                name="collecte_unique_abo_date_type",
            )
        ]
        indexes = [models.Index(fields=["tournee", "ordre"])]

    def __str__(self) -> str:
        return f"{self.domicile} · {self.date_effective:%d/%m} [{self.get_statut_display()}]"
