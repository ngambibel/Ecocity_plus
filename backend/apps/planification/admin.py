from django.contrib import admin

from apps.planification.models import CollectePlanifiee, Tournee


@admin.register(Tournee)
class TourneeAdmin(admin.ModelAdmin):
    list_display = ["zone", "date", "numero_voyage", "collecteur", "statut"]
    list_filter = ["statut", "date", "zone"]
    date_hierarchy = "date"


@admin.register(CollectePlanifiee)
class CollectePlanifieeAdmin(admin.ModelAdmin):
    list_display = ["domicile", "date_effective", "date_initiale", "type", "statut", "tournee"]
    list_filter = ["statut", "type", "date_effective"]
    search_fields = ["domicile__client__nom"]
    date_hierarchy = "date_effective"
