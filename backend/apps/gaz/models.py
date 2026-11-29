"""Livraison de gaz adossée à l'abonnement de collecte (fonctionnalité « gaz »).

Domaine :
- Un **dépôt partenaire** (`DepotPartenaire`) est un point de vente de bouteilles, géolocalisé,
  enregistré par un gérant (back-office) et cloisonné à sa ville.
- Le **stock** (`StockBouteille`) est tenu par dépôt et par **format** de bouteille (6 / 12,5 /
  38 kg), avec un **prix** propre au dépôt. Chaque mouvement (`MouvementStock`) est un fait
  horodaté, en ajout seul, pour tracer « gérer le stock ».
- Une **commande** (`CommandeGaz`) est passée par un client **ayant un abonnement de collecte
  actif**. La **1re commande de la période** se paie par Mobile Money à la commande ; les
  suivantes de la même période se paient **en espèces à la livraison** (règle dans `services.py`).

Argent : tout montant est un **entier FCFA** (`MontantFCFAField`), figé dans la commande au moment
où elle est passée (le prix du dépôt peut changer ensuite sans toucher une commande en cours).

Le lien commande ↔ paiement est porté **ici** (`CommandeGaz.paiement`, OneToOne), si bien que
`paiements` ne dépend jamais de `gaz` (pas de dépendance circulaire de migrations).
"""

from django.conf import settings
from django.contrib.gis.db import models as gis
from django.db import models
from simple_history.models import HistoricalRecords

from apps.comptes.models import valider_e164
from apps.core.models import ModeleBase
from apps.core.money import MontantFCFAField


class FormatBouteille(models.TextChoices):
    """Formats standard de bouteilles de gaz au Cameroun."""

    KG6 = "6kg", "6 kg"
    KG12 = "12.5kg", "12,5 kg"
    KG38 = "38kg", "38 kg"


class DepotPartenaire(ModeleBase):
    """Dépôt de gaz partenaire, géolocalisé, enregistré par un gérant (cloisonné ville)."""

    ville = models.ForeignKey(
        "zones.Ville", on_delete=models.PROTECT, related_name="depots_gaz", verbose_name="ville",
    )
    nom = models.CharField("nom", max_length=120)
    position = gis.PointField("position", geography=True, srid=4326)
    adresse = models.CharField("adresse / repère", max_length=255, blank=True, default="")
    telephone = models.CharField(
        "téléphone", max_length=16, blank=True, default="", validators=[valider_e164]
    )
    #: Frais de livraison (FCFA) ajoutés au prix du gaz, figés sur la commande au moment de
    #: commander. Offerts pour la 1re livraison des clients ayant payé l'abonnement à l'avance.
    frais_livraison = MontantFCFAField("frais de livraison", default=0)
    actif = models.BooleanField("actif", default=True)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="depots_gaz_crees",
    )

    history = HistoricalRecords()

    class Meta:
        verbose_name = "dépôt de gaz partenaire"
        verbose_name_plural = "dépôts de gaz partenaires"
        ordering = ["nom"]

    def __str__(self) -> str:
        return f"{self.nom} ({self.ville.code})"


class StockBouteille(ModeleBase):
    """Ligne de stock d'un format de bouteille dans un dépôt, avec son prix de vente."""

    depot = models.ForeignKey(DepotPartenaire, on_delete=models.CASCADE, related_name="stocks")
    format = models.CharField("format", max_length=10, choices=FormatBouteille.choices)
    quantite = models.PositiveIntegerField("quantité en stock", default=0)
    prix_unitaire = MontantFCFAField("prix unitaire")
    actif = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "stock de bouteilles"
        verbose_name_plural = "stocks de bouteilles"
        ordering = ["depot", "format"]
        constraints = [
            models.UniqueConstraint(fields=["depot", "format"], name="stock_unique_depot_format"),
        ]

    def __str__(self) -> str:
        return f"{self.depot.nom} · {self.get_format_display()} · {self.quantite} en stock"


class TypeMouvement(models.TextChoices):
    ENTREE = "entree", "Entrée (réassort)"
    SORTIE = "sortie", "Sortie (livraison)"
    INVENTAIRE = "inventaire", "Inventaire (correction)"


class MouvementStock(ModeleBase):
    """Mouvement de stock : fait horodaté, en **ajout seul** (traçabilité de la gestion du stock)."""

    stock = models.ForeignKey(StockBouteille, on_delete=models.CASCADE, related_name="mouvements")
    type = models.CharField(max_length=12, choices=TypeMouvement.choices)
    #: Variation appliquée au stock (signée : +réassort, −livraison). Pour un inventaire, variation
    #: menant de l'ancienne à la nouvelle quantité.
    delta = models.IntegerField("variation")
    quantite_apres = models.PositiveIntegerField("quantité après")
    commande = models.ForeignKey(
        "gaz.CommandeGaz", on_delete=models.SET_NULL, null=True, blank=True, related_name="mouvements",
    )
    par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="mouvements_stock_gaz",
    )
    motif = models.CharField("motif", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "mouvement de stock"
        ordering = ["-cree_le"]

    def __str__(self) -> str:
        return f"{self.get_type_display()} {self.delta:+d} → {self.quantite_apres} ({self.stock})"

    def save(self, *args, **kwargs):
        if self.pk is not None and MouvementStock.objects.filter(pk=self.pk).exists():
            raise ValueError("Un mouvement de stock est en ajout seul : pas de modification.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Un mouvement de stock est en ajout seul : pas de suppression.")


class Reglement(models.TextChoices):
    """Comment la commande se paie (déduit serveur à partir de l'abonnement, §règle)."""

    PREPAYE_MM = "prepaye_mm", "Prépayé (Mobile Money)"
    A_LA_LIVRAISON = "a_la_livraison", "À la livraison (espèces)"


class StatutCommande(models.TextChoices):
    EN_ATTENTE_PAIEMENT = "en_attente_paiement", "En attente de paiement"  # prépaiement MM
    A_LIVRER = "a_livrer", "À livrer"                                       # dans la file livreur
    EN_COURS = "en_cours", "En cours (enlevée au dépôt)"
    LIVREE = "livree", "Livrée"
    ANNULEE = "annulee", "Annulée"


class CommandeGaz(ModeleBase):
    """Commande d'une bouteille de gaz par un client, livrée à son domicile."""

    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="commandes_gaz")
    domicile = models.ForeignKey(
        "clients.Domicile", on_delete=models.PROTECT, related_name="commandes_gaz",
    )
    #: Abonnement de collecte (période) auquel la commande est rattachée : sert à la règle
    #: « 1re commande de la période = Mobile Money, suivantes = à la livraison ».
    abonnement = models.ForeignKey(
        "abonnements.Abonnement", on_delete=models.PROTECT, related_name="commandes_gaz",
    )
    format = models.CharField("format", max_length=10, choices=FormatBouteille.choices)
    quantite = models.PositiveSmallIntegerField("quantité", default=1)

    #: Prix figé à la commande (le tarif du dépôt peut changer ensuite).
    prix_unitaire = MontantFCFAField("prix unitaire figé")
    #: Frais de livraison figés (0 si offerts). Le `montant` total = gaz + frais (figé).
    frais_livraison = MontantFCFAField("frais de livraison figés", default=0)
    #: Vrai si les frais de livraison ont été **offerts** (1re livraison d'un client prépayé).
    livraison_offerte = models.BooleanField("livraison offerte", default=False)
    #: Échange de bouteille : vrai si le livreur **reprend une bouteille vide** et laisse une pleine
    #: (commandes suivantes) ; faux pour la toute 1re livraison, qui **fournit** la bouteille.
    avec_echange = models.BooleanField("échange vide↔pleine", default=False)
    montant = MontantFCFAField("montant total figé")
    reglement = models.CharField("règlement", max_length=16, choices=Reglement.choices)

    depot = models.ForeignKey(
        DepotPartenaire, on_delete=models.PROTECT, null=True, blank=True, related_name="commandes",
    )
    livreur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="livraisons_gaz", verbose_name="livreur",
    )
    statut = models.CharField(
        max_length=20, choices=StatutCommande.choices, default=StatutCommande.A_LIVRER, db_index=True,
    )
    #: Paiement associé (prépaiement MM **ou** espèces à la livraison). Lien porté côté gaz pour
    #: que `paiements` ne dépende pas de `gaz`. OneToOne : une commande a au plus un paiement.
    paiement = models.OneToOneField(
        "paiements.Paiement", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="commande_gaz",
    )

    assignee_le = models.DateTimeField("assignée le", null=True, blank=True)
    enlevee_le = models.DateTimeField("enlevée au dépôt le", null=True, blank=True)
    livree_le = models.DateTimeField("livrée le", null=True, blank=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = "commande de gaz"
        verbose_name_plural = "commandes de gaz"
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["statut", "cree_le"])]

    def __str__(self) -> str:
        return f"{self.client.nom} · {self.get_format_display()} ({self.get_statut_display()})"

    @property
    def visible_livreur(self) -> bool:
        """Dans la file du livreur (payée/à régler à la livraison, pas encore livrée)."""
        return self.statut in {StatutCommande.A_LIVRER, StatutCommande.EN_COURS}

    @property
    def paiement_a_la_livraison(self) -> bool:
        return self.reglement == Reglement.A_LA_LIVRAISON
