from django.contrib import admin

from apps.reclamations.models import Reclamation


@admin.register(Reclamation)
class ReclamationAdmin(admin.ModelAdmin):
    list_display = ["client", "statut", "echeance", "montant_avoir", "decide_par", "cree_le"]
    list_filter = ["statut"]
    search_fields = ["client__nom", "motif"]
    readonly_fields = ["echeance", "avoir", "montant_avoir"]
