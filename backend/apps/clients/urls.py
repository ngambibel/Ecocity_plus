from django.urls import path

from apps.clients import views

app_name = "clients"

urlpatterns = [
    path("clients/", views.clients_liste, name="liste"),
    path("clients/<uuid:pk>/", views.client_fiche, name="fiche"),
    path("qr-codes/", views.qrcodes_liste, name="qrcodes"),
    path("qr-codes/generer/", views.qr_generer_lot, name="qr-generer"),
    path("qr-codes/<uuid:pk>/desactiver/", views.qr_desactiver, name="qr-desactiver"),
    # Page publique d'inscription (prospect) — Étape 9
    path("rejoindre/", views.inscription, name="inscription"),
]
