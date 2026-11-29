"""Zones de collecte (architecture §2, scénario §2).

Une zone = une journée de travail d'un tricycle : un polygone dessiné par
l'administrateur, un binôme de jours de collecte, un prix plancher et une capacité
cible. Deux zones actives ne se chevauchent pas (vérifié au service).

Géométrie en `geography` SRID 4326 : les distances se mesurent en mètres et le
point-dans-polygone utilise `covers` (lookup supporté par geography).
"""

from django.conf import settings
from django.contrib.gis.db import models as gis
from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from simple_history.models import HistoricalRecords

from apps.core.dates import DIMANCHE, LUNDI
from apps.core.models import ModeleBase
from apps.core.money import MontantFCFAField


class Ville(ModeleBase):
    """Ville du réseau : unité d'organisation autonome (architecture multi-ville, Étape 10).

    Chaque ville est une équipe autonome : ses zones, son personnel (superviseur, agent,
    collecteur), ses clients et sa flotte lui sont propres, et sa collecte est indépendante
    des autres villes. Créée par un super-user dans l'admin Django. Le cloisonnement des
    données est garanti côté serveur (voir `apps.comptes.acces`).
    """

    code = models.CharField("code", max_length=20, unique=True)
    nom = models.CharField("nom", max_length=120)
    actif = models.BooleanField("active", default=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = "ville"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} — {self.nom}"


class Zone(ModeleBase):
    """Secteur géographique de collecte."""

    ville = models.ForeignKey(
        Ville, on_delete=models.PROTECT, related_name="zones", verbose_name="ville",
    )
    code = models.CharField("code", max_length=20, unique=True)
    nom = models.CharField("nom", max_length=120)
    polygone = gis.MultiPolygonField("polygone", geography=True, srid=4326)

    #: Jours de collecte (0 = lundi … 6 = dimanche). **Dérivés** des passages des tricycles
    #: (union) ; vides tant qu'aucun tricycle ne couvre la zone (aucune collecte générée alors).
    jours = ArrayField(
        models.IntegerField(), verbose_name="jours de collecte", default=list, blank=True
    )

    prix_plancher = MontantFCFAField("prix plancher mensuel")
    capacite_cible = models.PositiveIntegerField(
        "capacité cible (foyers/jour)", default=0,
        validators=[MinValueValidator(0), MaxValueValidator(10000)],
    )
    actif = models.BooleanField("active", default=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = "zone"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} — {self.nom}"

    def clean(self):
        from django.core.exceptions import ValidationError

        for j in self.jours:
            if not isinstance(j, int) or not (LUNDI <= j <= DIMANCHE):
                raise ValidationError({"jours": "Chaque jour est un entier 0 (lundi) à 6 (dimanche)."})
        if len(set(self.jours)) != len(self.jours):
            raise ValidationError({"jours": "Jours en double."})


class DecisionFerie(models.TextChoices):
    MAINTENIR = "maintenir", "Maintenir la collecte"
    REPORTER = "reporter", "Reporter à une autre date"
    ANNULER = "annuler", "Annuler la collecte"


class JourFerie(ModeleBase):
    """Jour férié saisi manuellement par l'administrateur (scénario §10).

    Aucun calendrier n'est chargé automatiquement. Pour chaque date, l'administrateur
    choisit ce que deviennent les collectes prévues : maintenir, reporter (vers une date
    choisie, p. ex. le dimanche) ou annuler (en prolongeant ou non les abonnements).
    Modifiable à tout moment ; l'application rejoue la décision (voir planification).
    """

    date = models.DateField("date", unique=True)
    nom = models.CharField("nom", max_length=120)
    decision = models.CharField(
        max_length=10, choices=DecisionFerie.choices, default=DecisionFerie.MAINTENIR
    )
    date_report = models.DateField("date de report", null=True, blank=True)
    prolonger = models.BooleanField(
        "prolonger les abonnements si annulé", default=False
    )
    decide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="jours_feries_decides",
    )
    decide_le = models.DateTimeField("décidé le", null=True, blank=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = "jour férié"
        verbose_name_plural = "jours fériés"
        ordering = ["-date"]

    def __str__(self) -> str:
        return f"{self.date:%d/%m/%Y} — {self.nom} ({self.get_decision_display()})"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.decision == DecisionFerie.REPORTER and self.date_report is None:
            raise ValidationError({"date_report": "Une date de report est obligatoire si « reporter »."})
        if self.date_report is not None and self.date_report == self.date:
            raise ValidationError({"date_report": "La date de report doit différer du jour férié."})
