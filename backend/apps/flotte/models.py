"""Flotte : tricycles, carburant, maintenance, pannes (architecture ; plan Étape 8).

Une zone = une journée de travail d'un tricycle. On suit le **coût réel** de chaque engin
(carburant, maintenance, amortissement) pour imputer les charges par tournée et mesurer la
rentabilité par zone. Le champ « tricycle principal » de la zone, reporté depuis l'Étape 3,
vit ici (évite une dépendance circulaire zones↔flotte : c'est flotte qui pointe vers zones).
"""

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models

from apps.core.models import ModeleBase
from apps.core.money import MontantFCFAField


class StatutTricycle(models.TextChoices):
    DISPONIBLE = "disponible", "Disponible"
    EN_PANNE = "en_panne", "En panne"
    MAINTENANCE = "maintenance", "En maintenance"
    HORS_SERVICE = "hors_service", "Hors service"


class Tricycle(ModeleBase):
    """Engin de collecte, rattaché à une zone principale."""

    ville = models.ForeignKey(
        "zones.Ville", on_delete=models.PROTECT, related_name="tricycles", verbose_name="ville",
    )
    code = models.CharField("code", max_length=20, unique=True)
    immatriculation = models.CharField("immatriculation", max_length=20, blank=True, default="")
    zone = models.ForeignKey(
        "zones.Zone", on_delete=models.SET_NULL, null=True, blank=True, related_name="tricycles"
    )
    #: Collecteur attitré : son engin par défaut, repris à la planification de ses tournées.
    #: Un collecteur n'est attitré qu'à un seul tricycle (contrainte d'unicité partielle ci-dessous).
    collecteur_attitre = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="tricycles_attitres", verbose_name="collecteur attitré",
    )
    statut = models.CharField(max_length=12, choices=StatutTricycle.choices, default=StatutTricycle.DISPONIBLE)
    actif = models.BooleanField("actif", default=True)
    km = models.PositiveIntegerField("kilométrage actuel", default=0)
    cout_acquisition = MontantFCFAField("coût d'acquisition", default=0)
    #: Durée d'amortissement linéaire en mois (pour imputer une part aux tournées).
    amortissement_mois = models.PositiveSmallIntegerField("amortissement (mois)", default=36)
    mis_en_service = models.DateField("mis en service", null=True, blank=True)

    class Meta:
        verbose_name = "tricycle"
        ordering = ["code"]
        constraints = [
            # Un collecteur conduit au plus un tricycle attitré (lien quasi 1-1).
            models.UniqueConstraint(
                fields=["collecteur_attitre"],
                condition=models.Q(collecteur_attitre__isnull=False),
                name="un_tricycle_attitre_par_collecteur",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} ({self.get_statut_display()})"

    @property
    def disponible(self) -> bool:
        return self.actif and self.statut == StatutTricycle.DISPONIBLE

    @property
    def amortissement_mensuel(self) -> int:
        """Part d'amortissement imputable par mois (coût ÷ durée), en FCFA entiers."""
        if not self.amortissement_mois:
            return 0
        return round(self.cout_acquisition / self.amortissement_mois)


class PleinCarburant(ModeleBase):
    """Plein de carburant (coût et litres réels, pour le coût au km)."""

    tricycle = models.ForeignKey(Tricycle, on_delete=models.CASCADE, related_name="pleins")
    date = models.DateField("date")
    litres = models.FloatField("litres")
    cout = MontantFCFAField("coût")
    km = models.PositiveIntegerField("kilométrage au plein", null=True, blank=True)
    par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="pleins_saisis"
    )

    class Meta:
        verbose_name = "plein de carburant"
        verbose_name_plural = "pleins de carburant"
        ordering = ["-date"]

    def __str__(self) -> str:
        return f"{self.tricycle.code} · {self.litres} L · {self.cout} FCFA"


class PlanMaintenance(ModeleBase):
    """Règle d'entretien périodique (seuil en km et/ou en jours)."""

    tricycle = models.ForeignKey(Tricycle, on_delete=models.CASCADE, related_name="plans_maintenance")
    libelle = models.CharField("libellé", max_length=120)
    seuil_km = models.PositiveIntegerField("seuil (km)", null=True, blank=True)
    seuil_jours = models.PositiveSmallIntegerField("seuil (jours)", null=True, blank=True)
    actif = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "plan de maintenance"
        verbose_name_plural = "plans de maintenance"

    def __str__(self) -> str:
        return f"{self.libelle} — {self.tricycle.code}"


class Maintenance(ModeleBase):
    """Opération de maintenance réalisée (coût imputé à la flotte)."""

    tricycle = models.ForeignKey(Tricycle, on_delete=models.CASCADE, related_name="maintenances")
    plan = models.ForeignKey(
        PlanMaintenance, on_delete=models.SET_NULL, null=True, blank=True, related_name="operations"
    )
    date = models.DateField("date")
    type = models.CharField("type", max_length=120)
    cout = MontantFCFAField("coût")
    km = models.PositiveIntegerField("kilométrage", null=True, blank=True)
    description = models.CharField("description", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "maintenance"
        ordering = ["-date"]

    def __str__(self) -> str:
        return f"{self.tricycle.code} · {self.type} ({self.date})"


class Panne(ModeleBase):
    """Panne d'un tricycle, éventuellement survenue en tournée."""

    tricycle = models.ForeignKey(Tricycle, on_delete=models.CASCADE, related_name="pannes")
    tournee = models.ForeignKey(
        "planification.Tournee", on_delete=models.SET_NULL, null=True, blank=True, related_name="pannes"
    )
    survenue_le = models.DateTimeField("survenue le")
    description = models.CharField("description", max_length=255)
    resolue = models.BooleanField("résolue", default=False)
    resolue_le = models.DateTimeField("résolue le", null=True, blank=True)

    class Meta:
        verbose_name = "panne"
        ordering = ["-survenue_le"]

    def __str__(self) -> str:
        return f"Panne {self.tricycle.code} ({self.survenue_le:%d/%m %H:%M})"


class PassageTricycle(ModeleBase):
    """Passage programmé d'un **tricycle** dans une **zone**, certains **jours de la semaine**.

    Un tricycle peut couvrir **plusieurs zones** (une ligne par zone), chacune avec ses jours
    de passage (0 = lundi … 6 = dimanche). Les jours de collecte d'une zone sont **l'union** des
    jours de passage des tricycles actifs qui la couvrent (recopiés dans `Zone.jours`, qui sert à
    générer le programme de collecte des clients). Un tricycle ne peut pas être dans **deux zones
    le même jour** (garanti au service, cohérent avec l'affectation des tournées).
    """

    tricycle = models.ForeignKey(
        Tricycle, on_delete=models.CASCADE, related_name="passages", verbose_name="tricycle"
    )
    zone = models.ForeignKey(
        "zones.Zone", on_delete=models.CASCADE, related_name="passages_tricycle", verbose_name="zone"
    )
    jours = ArrayField(models.IntegerField(), verbose_name="jours de passage", default=list)

    class Meta:
        verbose_name = "passage de tricycle"
        verbose_name_plural = "passages de tricycle"
        ordering = ["tricycle__code", "zone__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["tricycle", "zone"], name="un_passage_par_tricycle_zone"
            )
        ]

    def __str__(self) -> str:
        return f"{self.tricycle.code} → {self.zone.code} {self.jours}"
