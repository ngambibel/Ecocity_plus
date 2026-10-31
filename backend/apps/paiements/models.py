"""Paiements (architecture §2, scénario §4).

Avant l'argent réel (Étape 7, CamPay), seul le **paiement en espèces** existe : il est saisi
par le superviseur et matérialisé par un **reçu numéroté** via une séquence PostgreSQL
(gapless-monotone, indépendante des transactions). Un paiement confirmé déclenche la
souscription (abonnement au tarif figé + programme de collecte).
"""

from django.conf import settings
from django.db import models

from apps.core.models import ModeleBase
from apps.core.money import MontantFCFAField

#: Nom de la séquence PostgreSQL alimentant les numéros de reçu (créée en migration 0002).
SEQUENCE_RECU = "paiement_recu_seq"


class MoyenPaiement(models.TextChoices):
    ESPECES = "especes", "Espèces"
    MOBILE_MONEY = "mobile_money", "Mobile Money"  # Étape 7 (CamPay)


class StatutPaiement(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente"  # Mobile Money avant validation opérateur
    CONFIRME = "confirme", "Confirmé"
    ECHOUE = "echoue", "Échoué"


class Paiement(ModeleBase):
    """Un encaissement rattaché à un domicile, et à l'abonnement qu'il a ouvert."""

    client = models.ForeignKey(
        "clients.Client", on_delete=models.PROTECT, related_name="paiements"
    )
    domicile = models.ForeignKey(
        "clients.Domicile", on_delete=models.PROTECT, related_name="paiements"
    )
    abonnement = models.ForeignKey(
        "abonnements.Abonnement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paiements",
    )
    montant = MontantFCFAField("montant")
    duree_mois = models.PositiveSmallIntegerField("durée (mois)", default=1)
    moyen = models.CharField(max_length=15, choices=MoyenPaiement.choices, default=MoyenPaiement.ESPECES)
    statut = models.CharField(max_length=12, choices=StatutPaiement.choices, default=StatutPaiement.CONFIRME)

    #: Numéro de reçu (séquence PostgreSQL). Nul pour un paiement sans reçu papier.
    numero_recu = models.BigIntegerField("n° de reçu", null=True, blank=True, unique=True)
    #: Référence du fournisseur (Mobile Money) — vide pour les espèces.
    reference = models.CharField("référence fournisseur", max_length=120, blank=True, default="")
    encaisse_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paiements_encaisses",
    )

    class Meta:
        verbose_name = "paiement"
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["moyen", "statut"])]

    def __str__(self) -> str:
        return f"{self.recu or self.get_moyen_display()} · {self.montant} FCFA — {self.client.nom}"

    @property
    def recu(self) -> str:
        """Référence de reçu lisible, ex. « ESP-000042 »."""
        if self.numero_recu is None:
            return ""
        return f"ESP-{self.numero_recu:06d}"
