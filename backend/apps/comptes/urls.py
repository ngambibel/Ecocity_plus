"""Routes web du back-office pour les comptes (connexion / déconnexion)."""

from django.urls import path

from apps.comptes import views_web

app_name = "comptes_web"

urlpatterns = [
    path("connexion/", views_web.connexion, name="connexion"),
    path("connexion/code/", views_web.double_facteur, name="double-facteur"),
    path("deconnexion/", views_web.deconnexion, name="deconnexion"),
]
