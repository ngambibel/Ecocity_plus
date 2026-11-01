from django.urls import path

from apps.reclamations import views

app_name = "reclamations_web"

urlpatterns = [
    path("reclamations/", views.reclamations_liste, name="liste"),
    path("reclamations/<uuid:pk>/trancher/", views.reclamation_trancher, name="trancher"),
]
