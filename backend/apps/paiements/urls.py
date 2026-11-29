from django.urls import path

from apps.paiements import views

app_name = "paiements_web"

urlpatterns = [
    path("paiements/", views.paiements_liste, name="liste"),
    path("paiements/encaisser/", views.encaisser, name="encaisser"),
    path("paiements/ecarts/", views.ecarts, name="ecarts"),
    path("finances/", views.finances, name="finances"),
    path("finances/retrait/", views.retrait, name="retrait"),
    path("paiements/<uuid:pk>/", views.paiement_detail, name="detail"),
    path("paiements/<uuid:pk>/recu/", views.recu, name="recu"),
]
