"""Abonnements et avoirs (architecture §2, scénario §4-5).

- La période est un intervalle **semi-ouvert** `[début, fin)` : la fin d'un abonnement est
  exactement le début du suivant, sans jour perdu ni jour en double.
- Le **tarif est figé** dans l'abonnement au moment du paiement : une renégociation ultérieure
  ne modifie jamais une période en cours.
- Contrainte d'**exclusion** (PostgreSQL + btree_gist) : pas deux abonnements qui se chevauchent
  pour un même domicile (hors abonnements annulés).
"""

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.db import models
from django.db.models import Q
from simple_history.models import HistoricalRecords

from apps.core.models import ModeleBase
from apps.core.money import MontantFCFAField


class DureeMois(models.IntegerChoices):
    UN = 1, "1 mois"
    TROIS = 3, "3 mois"
    SIX = 6, "6 mois"


class StatutAbonnement(models.TextChoices):
    ACTIF = "actif", "Actif"
    EXPIRE = "expire", "Expiré"
    ANNULE = "annule", "Annulé"


class Abonnement(ModeleBase):
    """Période d'abonnement payée d'un domicile, au tarif figé."""

    domicile = models.ForeignKey("clients.Domicile", on_delete=models.PROTECT, related_name="abonnements")
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="abonnements")
    periode = DateRangeField("période [début, fin)")
    montant = MontantFCFAField("montant payé")
    tarif_mensuel = MontantFCFAField("tarif mensuel figé")
    duree_mois = models.PositiveSmallIntegerField("durée", choices=DureeMois.choices, default=DureeMois.UN)
    statut = models.CharField(max_length=10, choices=StatutAbonnement.choices, default=StatutAbonnement.ACTIF)

    history = HistoricalRecords()

    class Meta:
        verbose_name = "abonnement"
        ordering = ["-cree_le"]
        constraints = [
            ExclusionConstraint(
                name="abonnement_sans_chevauchement",
                expressions=[
                    ("domicile", RangeOperators.EQUAL),
                    ("periode", RangeOperators.OVERLAPS),
                ],
                condition=~Q(statut="annule"),
            )
        ]

    def __str__(self) -> str:
        return f"{self.domicile} · {self.periode.lower}→{self.periode.upper} ({self.get_statut_display()})"

    @property
    def debut(self):
        return self.periode.lower

    @property
    def fin(self):
        return self.periode.upper


class Avoir(ModeleBase):
    """Crédit accordé à un client (remboursement au prorata d'une collecte manquée, §10).

    Utilisé sur un prochain paiement. Le rattachement au paiement arrive à l'Étape 7.
    """

    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="avoirs")
    montant = MontantFCFAField("montant")
    motif = models.CharField("motif", max_length=255)
    utilise = models.BooleanField("utilisé", default=False)
    utilise_le = models.DateTimeField("utilisé le", null=True, blank=True)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="avoirs_crees"
    )

    class Meta:
        verbose_name = "avoir"
        ordering = ["-cree_le"]

    def __str__(self) -> str:
        return f"Avoir {self.montant} FCFA — {self.client.nom}"


class TypeRelance(models.TextChoices):
    #: Rappels quotidiens pendant les 7 derniers jours de l'abonnement, puis le jour J.
    J7 = "j7", "Rappel J-7"
    J6 = "j6", "Rappel J-6"
    J5 = "j5", "Rappel J-5"
    J4 = "j4", "Rappel J-4"
    J3 = "j3", "Rappel J-3"
    J2 = "j2", "Rappel J-2"
    J1 = "j1", "Rappel J-1"
    J0 = "j0", "Rappel J0 (expiration)"
    SUSPENSION = "suspension", "Avis de suspension"


class Relance(models.Model):
    """Relance envoyée pour un abonnement, **unique par (abonnement, type)** (§7.4).

    Garantit qu'un rappel n'est jamais envoyé deux fois, même si la tâche quotidienne est
    rejouée. Pas de `ModeleBase` : une relance est un simple fait horodaté, non modifiable.
    """

    abonnement = models.ForeignKey(Abonnement, on_delete=models.CASCADE, related_name="relances")
    type = models.CharField(max_length=12, choices=TypeRelance.choices)
    envoyee_le = models.DateTimeField("envoyée le", auto_now_add=True)

    class Meta:
        verbose_name = "relance"
        ordering = ["-envoyee_le"]
        constraints = [
            models.UniqueConstraint(fields=["abonnement", "type"], name="relance_unique_par_type")
        ]

    def __str__(self) -> str:
        return f"{self.get_type_display()} — {self.abonnement}"
