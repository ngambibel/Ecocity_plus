from django.contrib.gis import admin

from apps.zones.models import JourFerie, Ville, Zone


@admin.register(Ville)
class VilleAdmin(admin.ModelAdmin):
    list_display = ["code", "nom", "actif"]
    list_filter = ["actif"]
    search_fields = ["code", "nom"]


@admin.register(Zone)
class ZoneAdmin(admin.GISModelAdmin):
    list_display = ["code", "nom", "ville", "prix_plancher", "capacite_cible", "actif"]
    list_filter = ["ville", "actif"]
    search_fields = ["code", "nom"]
    list_select_related = ["ville"]


@admin.register(JourFerie)
class JourFerieAdmin(admin.ModelAdmin):
    list_display = ["date", "nom", "decision", "date_report", "prolonger"]
    list_filter = ["decision", "prolonger"]
    date_hierarchy = "date"
