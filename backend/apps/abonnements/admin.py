from django.contrib import admin

from apps.abonnements.models import Abonnement, Avoir


@admin.register(Abonnement)
class AbonnementAdmin(admin.ModelAdmin):
    list_display = ["domicile", "periode", "duree_mois", "montant", "tarif_mensuel", "statut"]
    list_filter = ["statut", "duree_mois"]
    search_fields = ["client__nom", "domicile__repere"]


@admin.register(Avoir)
class AvoirAdmin(admin.ModelAdmin):
    list_display = ["client", "montant", "motif", "utilise"]
    list_filter = ["utilise"]
    search_fields = ["client__nom"]
