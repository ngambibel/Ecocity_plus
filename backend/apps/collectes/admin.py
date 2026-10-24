from django.contrib import admin
from django.contrib.gis import admin as gis_admin

from apps.collectes.models import DecisionAbsence, Passage, PriseService, VidageDecharge


@admin.register(PriseService)
class PriseServiceAdmin(admin.ModelAdmin):
    list_display = ["tournee", "collecteur", "km_depart", "km_arrivee", "debut", "fin"]


@admin.register(Passage)
class PassageAdmin(gis_admin.GISModelAdmin):
    list_display = ["collecte", "statut", "methode", "distance_domicile", "suspect", "recu_le"]
    list_filter = ["statut", "methode", "suspect"]
    search_fields = ["identifiant_appareil"]


@admin.register(DecisionAbsence)
class DecisionAbsenceAdmin(admin.ModelAdmin):
    list_display = ["passage", "decision", "decide_par", "decide_le"]
    list_filter = ["decision"]


@admin.register(VidageDecharge)
class VidageDechargeAdmin(gis_admin.GISModelAdmin):
    list_display = ["tournee", "heure"]
