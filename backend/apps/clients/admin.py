from django.contrib import admin
from django.contrib.gis import admin as gis_admin

from apps.clients.models import Absence, Client, Domicile, QrCode


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ["nom", "telephone", "ville", "email"]
    list_filter = ["ville"]
    search_fields = ["nom", "telephone"]
    list_select_related = ["ville"]


@admin.register(Domicile)
class DomicileAdmin(gis_admin.GISModelAdmin):
    list_display = ["client", "zone", "volume", "statut", "actif"]
    list_filter = ["statut", "volume", "actif", "zone"]
    search_fields = ["client__nom", "repere"]


@admin.register(QrCode)
class QrCodeAdmin(admin.ModelAdmin):
    list_display = ["jeton", "statut", "domicile", "attribue_le"]
    list_filter = ["statut"]
    search_fields = ["jeton"]


@admin.register(Absence)
class AbsenceAdmin(admin.ModelAdmin):
    list_display = ["domicile", "debut", "fin", "prolonger", "annulee"]
    list_filter = ["annulee", "prolonger"]
    search_fields = ["domicile__client__nom"]
