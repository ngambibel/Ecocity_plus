"""Clients, domiciles et QR codes (architecture §2, scénario §3-4).

Points clés de modélisation (§2) :
- Le cycle de vie (statut) et l'abonnement sont portés par le **domicile**, pas le client :
  un client peut avoir un domicile Actif et un autre Suspendu. Son statut global est **calculé**.
- Un déménagement **crée un nouveau domicile** ; l'ancien est clos (historique GPS conservé).
- Le **QR code est un objet à part** : jeton aléatoire de 128 bits, sans nom/tarif/numéro,
  remplaçable sans toucher au client ; un QR désactivé est refusé au scan.
"""

from django.conf import settings
from django.contrib.gis.db import models as gis
from django.db import models
from simple_history.models import HistoricalRecords

from apps.comptes.models import valider_e164
from apps.core.models import ModeleBase


class StatutCycleVie(models.TextChoices):
    """Les six états du cycle de vie d'un domicile (scénario §4)."""

    PROSPECT = "prospect", "Prospect"       # enrôlé, non payé
    ACTIF = "actif", "Actif"                # collectes 2×/sem
    EN_GRACE = "en_grace", "En grâce"       # 3 jours de relances
    SUSPENDU = "suspendu", "Suspendu"       # plus de collecte
    ABSENT = "absent", "Absent"             # absence saisie
    RESILIE = "resilie", "Résilié"          # à reconquérir


class Volume(models.TextChoices):
    PETIT = "petit", "Petit producteur"
    MOYEN = "moyen", "Moyen producteur"
    GROS = "gros", "Gros producteur"


class StatutQr(models.TextChoices):
    LIBRE = "libre", "Libre"
    ATTRIBUE = "attribue", "Attribué"
    DESACTIVE = "desactive", "Désactivé"


#: Priorité d'agrégation pour le statut global du client (du « meilleur » au « pire »).
_PRIORITE_STATUT = (
    StatutCycleVie.ACTIF,
    StatutCycleVie.EN_GRACE,
    StatutCycleVie.ABSENT,
    StatutCycleVie.SUSPENDU,
    StatutCycleVie.PROSPECT,
    StatutCycleVie.RESILIE,
)


class Client(ModeleBase):
    """Personne abonnée. Peut avoir plusieurs domiciles."""

    ville = models.ForeignKey(
        "zones.Ville", on_delete=models.PROTECT, related_name="clients", verbose_name="ville",
    )
    nom = models.CharField("nom", max_length=120)
    telephone = models.CharField("téléphone Mobile Money", max_length=16, validators=[valider_e164])
    email = models.EmailField("e-mail", blank=True)
    parrain = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="filleuls"
    )

    class Meta:
        verbose_name = "client"
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom

    @property
    def statut_global(self) -> str:
        """Actif si au moins un domicile l'est ; sinon le meilleur statut présent (§2)."""
        statuts = set(self.domiciles.values_list("statut", flat=True))
        for statut in _PRIORITE_STATUT:
            if statut in statuts:
                return statut
        return StatutCycleVie.PROSPECT


class Domicile(ModeleBase):
    """Adresse physique fixe d'un client, rattachée à une zone."""

    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="domiciles")
    position = gis.PointField("position", geography=True, srid=4326)
    precision_gps = models.FloatField("précision GPS (m)", null=True, blank=True)
    zone = models.ForeignKey(
        "zones.Zone", on_delete=models.PROTECT, null=True, blank=True, related_name="domiciles"
    )
    repere = models.CharField("repère", max_length=255, blank=True)
    photo_entree = models.CharField("photo de l'entrée (clé objet)", max_length=255, blank=True)
    nb_personnes = models.PositiveSmallIntegerField("nombre de personnes", default=1)
    volume = models.CharField(max_length=10, choices=Volume.choices, default=Volume.MOYEN)
    statut = models.CharField(
        max_length=10, choices=StatutCycleVie.choices, default=StatutCycleVie.PROSPECT, db_index=True
    )
    actif = models.BooleanField("adresse ouverte", default=True)
    actif_depuis = models.DateField("actif depuis", null=True, blank=True)
    actif_jusquau = models.DateField("clos le", null=True, blank=True)

    #: Droit à **une livraison de gaz avec frais de livraison offerts** (clients ayant payé
    #: l'abonnement de collecte **à l'avance** à l'enrôlement). Consommé à la 1re commande de gaz
    #: tant que `livraison_gaz_offerte_avant` n'est pas dépassé (fin du 1er mois d'abonnement).
    livraison_gaz_offerte = models.BooleanField("livraison de gaz offerte", default=False)
    livraison_gaz_offerte_avant = models.DateField(
        "offre de livraison valable jusqu'au", null=True, blank=True
    )

    class Meta:
        verbose_name = "domicile"
        ordering = ["-cree_le"]

    def __str__(self) -> str:
        return f"{self.client.nom} — {self.repere or self.pk}"

    @property
    def hors_zone(self) -> bool:
        return self.zone_id is None


class QrCode(ModeleBase):
    """Autocollant QR : jeton non devinable, indépendant du domicile."""

    jeton = models.CharField("jeton", max_length=64, unique=True)
    statut = models.CharField(max_length=10, choices=StatutQr.choices, default=StatutQr.LIBRE, db_index=True)
    domicile = models.ForeignKey(
        Domicile, on_delete=models.SET_NULL, null=True, blank=True, related_name="qr_codes"
    )
    attribue_le = models.DateTimeField("attribué le", null=True, blank=True)

    class Meta:
        verbose_name = "QR code"
        verbose_name_plural = "QR codes"

    def __str__(self) -> str:
        return f"QR {self.jeton[:8]}… [{self.get_statut_display()}]"


class Absence(ModeleBase):
    """Absence d'un client pour un domicile (voyage, etc.), saisie manuellement (scénario §10).

    Seul l'administrateur ou le superviseur l'enregistre (dates, motif, prolongation). Pendant
    la période, les collectes du domicile sont retirées des tournées ; elles reprennent à la
    date de fin. Aucune règle automatique : décision au cas par cas, inscrite au journal d'audit.
    L'application de l'absence aux collectes vit dans `planification` (couche au-dessus).
    """

    domicile = models.ForeignKey(Domicile, on_delete=models.PROTECT, related_name="absences")
    debut = models.DateField("début")
    fin = models.DateField("fin")
    motif = models.CharField("motif", max_length=255, blank=True)
    prolonger = models.BooleanField("prolonger l'abonnement", default=False)
    nb_collectes_compensees = models.PositiveSmallIntegerField("collectes compensées", default=0)
    saisie_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="absences_saisies",
    )
    #: Signalée par le client (False) vs confirmée/appliquée par l'admin/superviseur (True).
    confirmee = models.BooleanField("confirmée (appliquée)", default=False)
    annulee = models.BooleanField("annulée", default=False)

    history = HistoricalRecords()

    class Meta:
        verbose_name = "absence"
        ordering = ["-debut"]

    def __str__(self) -> str:
        return f"{self.domicile.client.nom} absent {self.debut:%d/%m}–{self.fin:%d/%m}"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.fin < self.debut:
            raise ValidationError({"fin": "La date de fin ne peut précéder la date de début."})

    def couvre(self, jour) -> bool:
        """Vrai si `jour` tombe dans l'absence (bornes incluses) et qu'elle est active."""
        return not self.annulee and self.debut <= jour <= self.fin
