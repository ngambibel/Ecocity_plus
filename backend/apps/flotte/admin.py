from django.contrib import admin

from apps.flotte.models import (
    Maintenance,
    Panne,
    PassageTricycle,
    PlanMaintenance,
    PleinCarburant,
    Tricycle,
)


@admin.register(PassageTricycle)
class PassageTricycleAdmin(admin.ModelAdmin):
    list_display = ["tricycle", "zone", "jours"]
    list_filter = ["zone", "tricycle"]
    list_select_related = ["tricycle", "zone"]


@admin.register(Tricycle)
class TricycleAdmin(admin.ModelAdmin):
    list_display = ["code", "immatriculation", "ville", "zone", "statut", "actif", "km"]
    list_filter = ["statut", "actif", "ville", "zone"]
    search_fields = ["code", "immatriculation"]
    list_select_related = ["ville", "zone"]


@admin.register(PleinCarburant)
class PleinCarburantAdmin(admin.ModelAdmin):
    list_display = ["tricycle", "date", "litres", "cout", "km"]
    list_filter = ["tricycle"]


@admin.register(PlanMaintenance)
class PlanMaintenanceAdmin(admin.ModelAdmin):
    list_display = ["libelle", "tricycle", "seuil_km", "seuil_jours", "actif"]
    list_filter = ["actif", "tricycle"]


@admin.register(Maintenance)
class MaintenanceAdmin(admin.ModelAdmin):
    list_display = ["tricycle", "type", "date", "cout", "km"]
    list_filter = ["tricycle"]


@admin.register(Panne)
class PanneAdmin(admin.ModelAdmin):
    list_display = ["tricycle", "survenue_le", "resolue", "tournee"]
    list_filter = ["resolue", "tricycle"]
