from django.urls import path

from apps.tarification import views

app_name = "tarification"

urlpatterns = [
    path("tarification/", views.tarification_liste, name="liste"),
    path("tarification/<uuid:pk>/valider/", views.tarification_valider, name="valider"),
    path("tarification/<uuid:pk>/refuser/", views.tarification_refuser, name="refuser"),
]
