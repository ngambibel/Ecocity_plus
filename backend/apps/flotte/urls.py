from django.urls import path

from apps.flotte import views

app_name = "flotte_web"

urlpatterns = [
    path("flotte/", views.flotte_liste, name="liste"),
]
