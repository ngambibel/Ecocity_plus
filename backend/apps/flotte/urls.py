from django.urls import path

from apps.flotte import views

app_name = "flotte_web"

urlpatterns = [
    path("flotte/", views.flotte_liste, name="liste"),
    path("flotte/tricycles/nouveau/", views.tricycle_nouveau, name="tricycle-nouveau"),
    path("flotte/tricycles/<uuid:pk>/passages/", views.tricycle_passages, name="tricycle-passages"),
    path("flotte/collecteurs/nouveau/", views.collecteur_nouveau, name="collecteur-nouveau"),
    path("flotte/collecteurs/affecter/", views.collecteur_affecter_tricycle, name="collecteur-affecter"),
]
