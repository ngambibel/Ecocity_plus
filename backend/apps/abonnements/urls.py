from django.urls import path

from apps.abonnements import views

app_name = "abonnements_web"

urlpatterns = [
    path("relances/", views.relances_liste, name="relances"),
]
