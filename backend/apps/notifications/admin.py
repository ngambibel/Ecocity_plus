from django.contrib import admin

from apps.notifications.models import Message, ModeleMessage


@admin.register(ModeleMessage)
class ModeleMessageAdmin(admin.ModelAdmin):
    list_display = ["evenement", "canal", "actif"]
    list_filter = ["canal", "actif", "evenement"]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["cree_le", "canal", "destinataire", "evenement", "statut", "tentatives"]
    list_filter = ["canal", "statut", "evenement"]
    search_fields = ["destinataire__telephone", "identifiant_fournisseur"]
    readonly_fields = ["identifiant_fournisseur", "tentatives", "erreur"]
