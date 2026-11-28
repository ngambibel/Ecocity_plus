from django.urls import path

from apps.gaz import views

app_name = "gaz_web"

urlpatterns = [
    path("gaz/depots/", views.depots_liste, name="depots"),
    path("gaz/depots/nouveau/", views.depot_nouveau, name="depot-nouveau"),
    path("gaz/depots/<uuid:pk>/", views.depot_detail, name="depot-detail"),
    path("gaz/depots/<uuid:pk>/stock/", views.stock_ajouter, name="stock-ajouter"),
    path("gaz/stock/<uuid:pk>/mouvement/", views.stock_mouvement, name="stock-mouvement"),
    path("gaz/commandes/", views.commandes_liste, name="commandes"),
    path("gaz/livreurs/nouveau/", views.livreur_nouveau, name="livreur-nouveau"),
]
