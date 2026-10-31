from django.contrib import admin

from apps.paiements.models import EvenementWebhook, Paiement


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ["recu", "reference_interne", "client", "montant", "moyen", "operateur", "statut", "cree_le"]
    list_filter = ["moyen", "statut", "operateur", "origine"]
    search_fields = ["client__nom", "numero_recu", "reference", "reference_interne"]
    readonly_fields = ["numero_recu", "reference_interne"]


@admin.register(EvenementWebhook)
class EvenementWebhookAdmin(admin.ModelAdmin):
    list_display = ["fournisseur", "identifiant", "reference", "traite", "resultat", "cree_le"]
    list_filter = ["fournisseur", "traite"]
    search_fields = ["identifiant", "reference"]
    readonly_fields = ["payload"]
