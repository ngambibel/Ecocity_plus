from django.contrib import admin

from apps.paiements.models import EvenementWebhook, Paiement, Retrait


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ["recu", "reference_interne", "client", "montant", "moyen", "operateur", "statut", "cree_le"]
    list_filter = ["moyen", "statut", "operateur", "origine"]
    search_fields = ["client__nom", "numero_recu", "reference", "reference_interne"]
    readonly_fields = ["numero_recu", "reference_interne"]


@admin.register(Retrait)
class RetraitAdmin(admin.ModelAdmin):
    list_display = ["reference_interne", "ville", "montant", "beneficiaire", "statut", "demande_par", "cree_le"]
    list_filter = ["statut", "ville", "operateur"]
    search_fields = ["reference_interne", "reference", "beneficiaire"]
    readonly_fields = ["reference_interne", "reference"]


@admin.register(EvenementWebhook)
class EvenementWebhookAdmin(admin.ModelAdmin):
    list_display = ["fournisseur", "identifiant", "reference", "traite", "resultat", "cree_le"]
    list_filter = ["fournisseur", "traite"]
    search_fields = ["identifiant", "reference"]
    readonly_fields = ["payload"]
