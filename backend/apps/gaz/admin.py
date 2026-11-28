from django.contrib import admin

from apps.gaz.models import (
    CommandeGaz,
    DepotPartenaire,
    MouvementStock,
    StockBouteille,
)


class StockInline(admin.TabularInline):
    model = StockBouteille
    extra = 0


@admin.register(DepotPartenaire)
class DepotPartenaireAdmin(admin.ModelAdmin):
    list_display = ("nom", "ville", "telephone", "actif")
    list_filter = ("ville", "actif")
    search_fields = ("nom", "adresse")
    inlines = [StockInline]


@admin.register(StockBouteille)
class StockBouteilleAdmin(admin.ModelAdmin):
    list_display = ("depot", "format", "quantite", "prix_unitaire", "actif")
    list_filter = ("format", "actif", "depot__ville")


@admin.register(CommandeGaz)
class CommandeGazAdmin(admin.ModelAdmin):
    list_display = ("client", "format", "quantite", "reglement", "statut", "livreur", "cree_le")
    list_filter = ("statut", "reglement", "format")
    search_fields = ("client__nom",)
    raw_id_fields = ("client", "domicile", "abonnement", "depot", "livreur", "paiement")


@admin.register(MouvementStock)
class MouvementStockAdmin(admin.ModelAdmin):
    list_display = ("stock", "type", "delta", "quantite_apres", "par", "cree_le")
    list_filter = ("type",)
