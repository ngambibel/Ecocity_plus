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
    # Absences (signalements client traités par l'admin) — Étape 9
    path("absences/", views.absences_liste, name="absences"),
    path("absences/<uuid:pk>/appliquer/", views.absence_appliquer, name="absence-appliquer"),
    path("absences/<uuid:pk>/annuler/", views.absence_annuler, name="absence-annuler"),
]
