"""Réclamations (plan Étape 8, scénario §9).

Le client **conteste** une collecte depuis son app **sous 24 h** ; le superviseur tranche
avec une **échéance de 48 h**. Une réclamation acceptée donne lieu à un **avoir au prorata**
(valeur d'une collecte = montant de l'abonnement ÷ collectes réelles de la période).
"""

from django.conf import settings
from django.db import models

from apps.core.models import ModeleBase
from apps.core.money import MontantFCFAField


class StatutReclamation(models.TextChoices):
    OUVERTE = "ouverte", "Ouverte"
    ACCEPTEE = "acceptee", "Acceptée"
    REJETEE = "rejetee", "Rejetée"


class Reclamation(ModeleBase):
    """Contestation d'une collecte par le client."""

    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="reclamations")
    collecte = models.ForeignKey(
        "planification.CollectePlanifiee", on_delete=models.PROTECT, related_name="reclamations"
    )
    passage = models.ForeignKey(
        "collectes.Passage", on_delete=models.SET_NULL, null=True, blank=True, related_name="reclamations"
    )
    motif = models.CharField("motif", max_length=255)
    statut = models.CharField(max_length=10, choices=StatutReclamation.choices, default=StatutReclamation.OUVERTE)
    #: Échéance de décision (48 h après l'ouverture).
    echeance = models.DateTimeField("échéance de décision")
    decide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reclamations_decidees"
    )
    decide_le = models.DateTimeField("décidée le", null=True, blank=True)
    commentaire = models.CharField("commentaire", max_length=255, blank=True, default="")
    avoir = models.ForeignKey(
        "abonnements.Avoir", on_delete=models.SET_NULL, null=True, blank=True, related_name="reclamations"
    )
    montant_avoir = MontantFCFAField("montant de l'avoir", default=0)

    class Meta:
        verbose_name = "réclamation"
        ordering = ["-cree_le"]

    def __str__(self) -> str:
        return f"Réclamation {self.client.nom} — {self.get_statut_display()}"

    @property
    def en_retard(self) -> bool:
        """Ouverte au-delà de l'échéance de 48 h."""
        from apps.core.dates import maintenant

        return self.statut == StatutReclamation.OUVERTE and maintenant() > self.echeance
