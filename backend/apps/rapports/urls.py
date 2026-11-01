from django.urls import path

from apps.rapports import views

app_name = "rapports_web"

urlpatterns = [
    path("", views.tableau_de_bord, name="tableau-de-bord"),
    path("rentabilite/", views.rentabilite, name="rentabilite"),
    path("rapports/", views.exports, name="exports"),
    path("rapports/telecharger/", views.telecharger_export, name="telecharger"),
]
