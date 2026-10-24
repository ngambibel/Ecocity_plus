from django.urls import path

from apps.zones import views

app_name = "zones"

urlpatterns = [
    path("zones/", views.zones_liste, name="liste"),
    path("zones/nouvelle/", views.zone_nouvelle, name="nouvelle"),
]
