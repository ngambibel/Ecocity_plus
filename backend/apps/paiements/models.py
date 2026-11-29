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


class NaturePaiement(models.TextChoices):
    """Ce que paie l'encaissement : un abonnement de collecte, ou une commande de gaz.

    Le pipeline Mobile Money (webhook, réconciliation, crédit idempotent) est **commun** aux deux ;
    seule la conséquence du crédit diffère (souscrire un abonnement vs confirmer une commande gaz).
    """

    ABONNEMENT = "abonnement", "Abonnement de collecte"
    GAZ = "gaz", "Commande de gaz"


class StatutPaiement(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente"  # Mobile Money avant validation opérateur
    CONFIRME = "confirme", "Confirmé"
    ECHOUE = "echoue", "Échoué"


class Operateur(models.TextChoices):
    MTN = "mtn", "MTN Mobile Money"
    ORANGE = "orange", "Orange Money"


class OriginePaiement(models.TextChoices):
    SUPERVISEUR = "superviseur", "Superviseur (espèces ou saisie)"
    BOUTON = "bouton", "Bouton « Renouveler » (app client)"
    SCAN_QR = "scan_qr", "Scan du QR (app client)"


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
    #: Nature de l'encaissement : abonnement de collecte (défaut, historique) ou commande de gaz.
    #: La commande de gaz associée est accessible via le reverse OneToOne `self.commande_gaz`.
    nature = models.CharField(
        max_length=12, choices=NaturePaiement.choices, default=NaturePaiement.ABONNEMENT, db_index=True,
    )
    statut = models.CharField(max_length=12, choices=StatutPaiement.choices, default=StatutPaiement.CONFIRME)

    #: Numéro de reçu (séquence PostgreSQL). Nul pour un paiement sans reçu papier.
    numero_recu = models.BigIntegerField("n° de reçu", null=True, blank=True, unique=True)
    #: Référence interne préfixe + ULID (Mobile Money) ; sert d'external_reference au fournisseur.
    reference_interne = models.CharField(
        "référence interne", max_length=40, null=True, blank=True, unique=True
    )
    #: Référence du fournisseur (transaction CamPay) — vide pour les espèces.
    reference = models.CharField("référence fournisseur", max_length=120, blank=True, default="")
    operateur = models.CharField("opérateur", max_length=10, choices=Operateur.choices, blank=True, default="")
    origine = models.CharField(
        "origine", max_length=12, choices=OriginePaiement.choices, default=OriginePaiement.SUPERVISEUR
    )
    payeur = models.CharField("téléphone du payeur", max_length=16, blank=True, default="")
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
        """Référence de reçu lisible, ex. « ESP-000042 » (abonnement) ou « GAZ-000042 » (gaz)."""
        if self.numero_recu is None:
            return ""
        prefixe = "GAZ" if self.nature == NaturePaiement.GAZ else "ESP"
        return f"{prefixe}-{self.numero_recu:06d}"


class StatutRetrait(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente"  # décaissement lancé, pas encore confirmé
    CONFIRME = "confirme", "Confirmé"
    ECHOUE = "echoue", "Échoué"


class Retrait(ModeleBase):
    """Retrait de fonds (décaissement Mobile Money) demandé par le gérant d'une **ville**.

    Chaque ville retire son propre argent : le montant retirable est plafonné au **registre
    interne** de la ville (encaissements Mobile Money confirmés − retraits déjà engagés),
    calculé dans `apps.paiements.finances`. Le décaissement réel sort l'argent du compte CamPay
    **global** (un seul solde côté fournisseur). Sécurisé par un code Google Authenticator (TOTP)
    avec blocage après 3 échecs. La trace est créée **avant** l'appel réseau (jamais d'appel
    fournisseur dans une transaction, cf. cahier §1).
    """

    ville = models.ForeignKey(
        "zones.Ville", on_delete=models.PROTECT, related_name="retraits", verbose_name="ville"
    )
    montant = MontantFCFAField("montant")
    beneficiaire = models.CharField("téléphone bénéficiaire", max_length=16)
    operateur = models.CharField(
        "opérateur", max_length=10, choices=Operateur.choices, blank=True, default=""
    )
    statut = models.CharField(
        max_length=12, choices=StatutRetrait.choices, default=StatutRetrait.EN_ATTENTE, db_index=True
    )
    #: Référence interne (préfixe RET + ULID) ; sert d'external_reference au fournisseur.
    reference_interne = models.CharField(
        "référence interne", max_length=40, null=True, blank=True, unique=True
    )
    #: Référence du fournisseur (transaction CamPay) — vide tant que non lancé.
    reference = models.CharField("référence fournisseur", max_length=120, blank=True, default="")
    demande_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="retraits_demandes",
    )
    erreur = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "retrait"
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["ville", "statut"])]

    def __str__(self) -> str:
        return f"Retrait {self.montant} FCFA → {self.beneficiaire} [{self.get_statut_display()}]"


class EvenementWebhook(ModeleBase):
    """Notification brute reçue d'un fournisseur de paiement (CamPay).

    Le webhook n'est qu'un **signal** : on enregistre le brut, on répond 200, puis une tâche
    relit le statut chez le fournisseur et crédite. L'unicité `(fournisseur, identifiant)`
    garantit qu'un webhook rejoué (doublon) n'est traité **qu'une seule fois**.
    """

    fournisseur = models.CharField("fournisseur", max_length=30, default="campay")
    identifiant = models.CharField("identifiant fournisseur", max_length=120)
    payload = models.JSONField("charge brute", default=dict)
    reference = models.CharField("référence interne visée", max_length=40, blank=True, default="")
    traite = models.BooleanField("traité", default=False)
    resultat = models.CharField("résultat du traitement", max_length=120, blank=True, default="")
    paiement = models.ForeignKey(
        Paiement, on_delete=models.SET_NULL, null=True, blank=True, related_name="evenements"
    )

    class Meta:
        verbose_name = "événement webhook"
        verbose_name_plural = "événements webhook"
        ordering = ["-cree_le"]
        constraints = [
            models.UniqueConstraint(
                fields=["fournisseur", "identifiant"], name="webhook_unique_par_fournisseur"
            )
        ]

    def __str__(self) -> str:
        return f"{self.fournisseur}:{self.identifiant} ({'traité' if self.traite else 'reçu'})"
