"""Routage API gaz : client (sous /api/v1/moi/gaz/) et livreur (sous /api/v1/livreur/)."""

from django.urls import path

from apps.gaz.api import views

app_name = "gaz_api"

# Monté sous /api/v1/moi/gaz/ (rôle client).
client_patterns = [
    path("stock/", views.StockGazView.as_view(), name="stock"),
    path("commandes/", views.CommandesGazView.as_view(), name="commandes"),
    path("commandes/<uuid:pk>/", views.CommandeGazDetailView.as_view(), name="commande-detail"),
]

# Monté sous /api/v1/livreur/ (rôle livreur).
livreur_patterns = [
    path("commandes/", views.LivreurCommandesView.as_view(), name="livreur-commandes"),
    path("commandes/<uuid:pk>/prendre/", views.LivreurPrendreView.as_view(), name="livreur-prendre"),
    path("commandes/<uuid:pk>/enlever/", views.LivreurEnleverView.as_view(), name="livreur-enlever"),
    path("commandes/<uuid:pk>/livrer/", views.LivreurLivrerView.as_view(), name="livreur-livrer"),
    path("depots/", views.LivreurDepotsView.as_view(), name="livreur-depots"),
]
