from django.contrib.gis import admin

from apps.zones.models import JourFerie, Zone


@admin.register(Zone)
class ZoneAdmin(admin.GISModelAdmin):
    list_display = ["code", "nom", "prix_plancher", "capacite_cible", "actif"]
    list_filter = ["actif"]
    search_fields = ["code", "nom"]


@admin.register(JourFerie)
class JourFerieAdmin(admin.ModelAdmin):
    list_display = ["date", "nom", "decision", "date_report", "prolonger"]
    list_filter = ["decision", "prolonger"]
    date_hierarchy = "date"
