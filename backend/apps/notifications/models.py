"""Notifications multicanal (architecture §10).

- `ModeleMessage` : le gabarit d'un (événement, canal) — sujet + corps avec variables.
- `Message` : un envoi concret à un destinataire, avec suivi du statut.

Canaux : push (app) et e-mail par défaut ; le SMS est réservé à deux cas (il atteint le
client même sans données mobiles). Les montants affichés restent en entiers FCFA.
"""

from django.conf import settings
from django.db import models

from apps.core.models import ModeleBase


class Canal(models.TextChoices):
    PUSH = "push", "Notification push"
    EMAIL = "email", "E-mail"
    SMS = "sms", "SMS"


class Evenement(models.TextChoices):
    """Événements déclencheurs connus (enrichis au fil des étapes)."""

    PAIEMENT_CONFIRME = "paiement_confirme", "Paiement confirmé"
    ABONNEMENT_BIENTOT_EXPIRE = "abonnement_bientot_expire", "Abonnement bientôt expiré"
    ABONNEMENT_SUSPENDU = "abonnement_suspendu", "Abonnement suspendu"
    PASSAGE_EFFECTUE = "passage_effectue", "Passage effectué"
    TOURNEE_MODIFIEE = "tournee_modifiee", "Tournée modifiée"
    PROSPECT_INSCRIT = "prospect_inscrit", "Nouveau prospect inscrit"


class Statut(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente"
    ENVOYE = "envoye", "Envoyé"
    RECU = "recu", "Reçu"
    ECHEC = "echec", "Échec"


class ModeleMessage(ModeleBase):
    """Gabarit paramétrable par (événement, canal). Variables au format `{nom}`."""

    evenement = models.CharField(max_length=40, choices=Evenement.choices)
    canal = models.CharField(max_length=10, choices=Canal.choices)
    sujet = models.CharField("sujet", max_length=200, blank=True)  # e-mail/push
    corps = models.TextField("corps")
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = "modèle de message"
        verbose_name_plural = "modèles de message"
        constraints = [
            models.UniqueConstraint(
                fields=["evenement", "canal"], name="un_gabarit_par_evenement_canal"
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_evenement_display()} · {self.get_canal_display()}"


class Message(ModeleBase):
    """Un envoi concret, tracé de bout en bout (envoyé → reçu / échec)."""

    destinataire = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="messages"
    )
    evenement = models.CharField(max_length=40, choices=Evenement.choices)
    canal = models.CharField(max_length=10, choices=Canal.choices)
    sujet = models.CharField(max_length=200, blank=True)
    corps = models.TextField()
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE, db_index=True)
    identifiant_fournisseur = models.CharField(max_length=255, blank=True)
    tentatives = models.PositiveSmallIntegerField(default=0)
    erreur = models.TextField(blank=True)

    class Meta:
        verbose_name = "message"
        ordering = ["-cree_le"]

    def __str__(self) -> str:
        return f"{self.get_canal_display()} → {self.destinataire} [{self.get_statut_display()}]"


class NotificationInterne(ModeleBase):
    """Notification **in-app du back-office** (la « cloche » que voient les administrateurs).

    Indépendante des canaux push/e-mail (qui dépendent d'un appareil/adresse) : elle est
    toujours visible dès que l'admin ouvre le back-office. Un enregistrement par destinataire.
    """

    destinataire = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications_internes"
    )
    evenement = models.CharField(max_length=40, choices=Evenement.choices)
    titre = models.CharField(max_length=200)
    corps = models.TextField(blank=True)
    lien = models.CharField("lien back-office", max_length=300, blank=True)
    lue = models.BooleanField(default=False, db_index=True)

    class Meta:
        verbose_name = "notification interne"
        verbose_name_plural = "notifications internes"
        ordering = ["-cree_le"]

    def __str__(self) -> str:
        return f"{self.titre} → {self.destinataire} [{'lue' if self.lue else 'non lue'}]"
