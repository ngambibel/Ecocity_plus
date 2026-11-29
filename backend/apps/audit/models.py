"""Journal d'audit maison (architecture §11).

Trace les **actions sensibles** (fraude interne surtout) : qui, quoi, sur quel objet,
état avant/après, depuis quelle IP. Le journal est en **ajout seul** : une entrée ne se
modifie ni ne se supprime (garantie dans `save`/`delete`). L'historique fin des champs
de `Zone`, `FicheTarifaire`, `Abonnement`, `Paiement` reste porté par django-simple-history.
"""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.core.models import ModeleBase


class Action(models.TextChoices):
    """Actions sensibles à journaliser (§11)."""

    MODIF_TARIF = "modif_tarif", "Modification de tarif"
    PAIEMENT_ESPECES = "paiement_especes", "Paiement en espèces"
    ANNULATION_COLLECTE = "annulation_collecte", "Annulation de collecte"
    DECISION_FERIE = "decision_ferie", "Décision de jour férié"
    ABSENCE = "absence", "Saisie ou modification d'absence"
    DECISION_ABSENT = "decision_absent", "Décision sur un client absent"
    REAFFECTATION = "reaffectation", "Réaffectation de tournée"
    DESACTIVATION_UTILISATEUR = "desactivation_utilisateur", "Désactivation d'utilisateur"
    CREATION_UTILISATEUR = "creation_utilisateur", "Création d'utilisateur"
    CREATION_TRICYCLE = "creation_tricycle", "Création de tricycle"
    AFFECTATION_TRICYCLE = "affectation_tricycle", "Affectation de tricycle attitré"
    PASSAGE_TRICYCLE = "passage_tricycle", "Zones & jours de passage d'un tricycle"
    GAZ_COMMANDE = "gaz_commande", "Commande de gaz passée"
    GAZ_LIVRAISON_ESPECES = "gaz_livraison_especes", "Livraison de gaz payée en espèces"
    GAZ_STOCK_MOUVEMENT = "gaz_stock_mouvement", "Mouvement de stock de gaz"
    RETRAIT = "retrait", "Retrait de fonds (décaissement)"
    RETRAIT_ECHEC_2FA = "retrait_echec_2fa", "Échec du code 2FA sur un retrait"


class JournalAudit(ModeleBase):
    """Une entrée d'audit, immuable."""

    acteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="actions_audit",
    )
    action = models.CharField(max_length=40, choices=Action.choices, db_index=True)

    # Objet visé (polymorphe) : tarif, paiement, collecte, utilisateur…
    objet_type = models.ForeignKey(
        ContentType, on_delete=models.SET_NULL, null=True, blank=True
    )
    objet_id = models.CharField(max_length=64, blank=True, default="")
    objet = GenericForeignKey("objet_type", "objet_id")

    avant = models.JSONField("état avant", null=True, blank=True)
    apres = models.JSONField("état après", null=True, blank=True)
    adresse_ip = models.GenericIPAddressField("adresse IP", null=True, blank=True)

    class Meta:
        verbose_name = "entrée d'audit"
        verbose_name_plural = "journal d'audit"
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["objet_type", "objet_id"])]

    def __str__(self) -> str:
        qui = self.acteur or "système"
        return f"{self.get_action_display()} par {qui} le {self.cree_le:%Y-%m-%d %H:%M}"

    def save(self, *args, **kwargs):
        if self.pk is not None and JournalAudit.objects.filter(pk=self.pk).exists():
            raise ValueError("Le journal d'audit est en ajout seul : pas de modification.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Le journal d'audit est en ajout seul : pas de suppression.")
