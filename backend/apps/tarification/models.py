"""Fiche tarifaire négociée par domicile (architecture §2, scénario §4).

Chaque domicile a son tarif mensuel négocié à l'enrôlement. Sous le plancher de la
zone, la fiche part en validation chez l'administrateur. Toute modification est
historisée et ne s'applique qu'au prochain renouvellement (le tarif est figé dans
l'abonnement au paiement, Étape 4). Une seule fiche est « en vigueur » par domicile.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models
from simple_history.models import HistoricalRecords

from apps.core.models import ModeleBase
from apps.core.money import MontantFCFAField


class StatutFiche(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente de validation"
    VALIDEE = "validee", "Validée"
    REFUSEE = "refusee", "Refusée"


class FicheTarifaire(ModeleBase):
    """Tarif mensuel négocié d'un domicile, avec historique complet."""

    domicile = models.ForeignKey(
        "clients.Domicile", on_delete=models.PROTECT, related_name="fiches_tarifaires"
    )
    montant_mensuel = MontantFCFAField("montant mensuel")
    remise_pct = models.PositiveSmallIntegerField(
        "remise (%)", default=0, validators=[MaxValueValidator(100)]
    )
    motif = models.CharField("motif de la négociation", max_length=255, blank=True)
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="fiches_proposees"
    )
    statut = models.CharField(
        max_length=12, choices=StatutFiche.choices, default=StatutFiche.EN_ATTENTE, db_index=True
    )
    validee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="fiches_validees",
    )
    applicable_a_partir_du = models.DateField("applicable à partir du")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "fiche tarifaire"
        ordering = ["-applicable_a_partir_du", "-cree_le"]

    def __str__(self) -> str:
        return f"{self.domicile} — {self.montant_mensuel} FCFA/mois [{self.get_statut_display()}]"
