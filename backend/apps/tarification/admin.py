from django.contrib import admin

from apps.tarification.models import FicheTarifaire


@admin.register(FicheTarifaire)
class FicheTarifaireAdmin(admin.ModelAdmin):
    list_display = ["domicile", "montant_mensuel", "remise_pct", "statut", "applicable_a_partir_du"]
    list_filter = ["statut"]
    search_fields = ["domicile__client__nom"]
    autocomplete_fields = ["domicile"]
