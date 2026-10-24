"""Collectes sur le terrain (architecture §2, scénario §6).

- `PriseService` : début de journée du collecteur (kilométrage, jauge, check-list bloquante).
- `Passage` : la validation d'une collecte (scan QR ou photo), **géorepérée à 50 m**, horodatée
  par l'appareil ; l'identifiant généré par l'appareil est **unique** (synchronisation idempotente).
- `DecisionAbsence` : décision du superviseur sur un passage « client absent / poubelle non sortie ».
- `VidageDecharge` : passage au point de décharge (mesure le nombre de voyages).
"""

from django.conf import settings
from django.contrib.gis.db import models as gis
from django.db import models

from apps.core.models import ModeleBase


class PriseService(ModeleBase):
    """Prise de service d'un collecteur sur une tournée (une par tournée)."""

    tournee = models.OneToOneField(
        "planification.Tournee", on_delete=models.CASCADE, related_name="prise_service"
    )
    collecteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="prises_service"
    )
    km_depart = models.PositiveIntegerField("kilométrage de départ")
    km_arrivee = models.PositiveIntegerField("kilométrage d'arrivée", null=True, blank=True)
    photo_jauge = models.CharField("photo de la jauge (clé objet)", max_length=255, blank=True)
    checklist = models.JSONField("check-list", default=dict)  # {pneus: ok, freins: ok, bache: ok}
    debut = models.DateTimeField("début", null=True, blank=True)
    fin = models.DateTimeField("fin", null=True, blank=True)

    class Meta:
        verbose_name = "prise de service"
        verbose_name_plural = "prises de service"

    def __str__(self) -> str:
        return f"Prise de service {self.tournee}"


class MethodePassage(models.TextChoices):
    QR = "qr", "Scan QR"
    PHOTO = "photo", "Photo (sans scan)"


class StatutPassage(models.TextChoices):
    COLLECTE = "collecte", "Collecté"
    CLIENT_ABSENT = "client_absent", "Poubelle absente / client absent"
    ACCES_IMPOSSIBLE = "acces_impossible", "Accès impossible"
    REFUS = "refus", "Refus du client"


#: Statuts d'incident (tout sauf « collecté ») : photo obligatoire (§6).
STATUTS_INCIDENT = (StatutPassage.CLIENT_ABSENT, StatutPassage.ACCES_IMPOSSIBLE, StatutPassage.REFUS)


class Passage(ModeleBase):
    """Validation (ou incident) d'une collecte sur le terrain."""

    collecte = models.ForeignKey(
        "planification.CollectePlanifiee", on_delete=models.PROTECT, related_name="passages"
    )
    identifiant_appareil = models.CharField("identifiant généré par l'appareil", max_length=128, unique=True)
    horodatage_appareil = models.DateTimeField("horodatage appareil")
    recu_le = models.DateTimeField("reçu le", auto_now_add=True)
    position = gis.PointField("position", geography=True, srid=4326)
    precision_gps = models.FloatField("précision GPS (m)", null=True, blank=True)
    distance_domicile = models.FloatField("distance au domicile (m)", null=True, blank=True)
    methode = models.CharField(max_length=6, choices=MethodePassage.choices)
    statut = models.CharField(max_length=20, choices=StatutPassage.choices)
    photo = models.CharField("photo (clé objet)", max_length=255, blank=True)
    collecteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="passages"
    )
    appareil = models.ForeignKey(
        "comptes.Appareil", on_delete=models.SET_NULL, null=True, blank=True, related_name="passages"
    )
    suspect = models.BooleanField("suspect (validation par photo)", default=False)

    class Meta:
        verbose_name = "passage"
        ordering = ["-recu_le"]

    def __str__(self) -> str:
        return f"Passage {self.collecte} [{self.get_statut_display()}]"


class DecisionAbsenceCollecte(models.TextChoices):
    EFFECTUEE = "effectuee", "Comptée effectuée (le collecteur s'est déplacé)"
    RATTRAPAGE = "rattrapage", "Rattrapage"


class DecisionAbsence(ModeleBase):
    """Décision du superviseur sur un passage « client absent / poubelle non sortie » (§10)."""

    passage = models.OneToOneField(Passage, on_delete=models.CASCADE, related_name="decision_absence")
    decision = models.CharField(max_length=12, choices=DecisionAbsenceCollecte.choices)
    decide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="decisions_absence",
    )
    decide_le = models.DateTimeField("décidé le", null=True, blank=True)
    commentaire = models.CharField("commentaire", max_length=255, blank=True)

    class Meta:
        verbose_name = "décision d'absence"
        verbose_name_plural = "décisions d'absence"

    def __str__(self) -> str:
        return f"Décision {self.get_decision_display()} — {self.passage}"


class VidageDecharge(ModeleBase):
    """Passage au point de décharge quand le tricycle est plein (compte les voyages)."""

    tournee = models.ForeignKey("planification.Tournee", on_delete=models.CASCADE, related_name="vidages")
    heure = models.DateTimeField("heure")
    position = gis.PointField("position", geography=True, srid=4326, null=True, blank=True)

    class Meta:
        verbose_name = "vidage à la décharge"
        verbose_name_plural = "vidages à la décharge"

    def __str__(self) -> str:
        return f"Vidage {self.tournee} à {self.heure:%H:%M}"
