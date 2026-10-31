from django.contrib import admin

from apps.paiements.models import Paiement


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ["recu", "client", "montant", "moyen", "statut", "encaisse_par", "cree_le"]
    list_filter = ["moyen", "statut"]
    search_fields = ["client__nom", "numero_recu", "reference"]
    readonly_fields = ["numero_recu"]
