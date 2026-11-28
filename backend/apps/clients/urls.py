from django.urls import path

from apps.clients import views

app_name = "clients"

urlpatterns = [
    path("clients/", views.clients_liste, name="liste"),
    path("clients/tarif/", views.tarif_proposer, name="tarif-proposer"),
    path("clients/<uuid:pk>/", views.client_fiche, name="fiche"),
    path("qr-codes/", views.qrcodes_liste, name="qrcodes"),
    path("qr-codes/generer/", views.qr_generer_lot, name="qr-generer"),
    path("qr-codes/<uuid:pk>/desactiver/", views.qr_desactiver, name="qr-desactiver"),
    # PDF des QR (fiche individuelle d'un domicile, planche d'une zone 9/page)
    path("qr-codes/domicile/<uuid:pk>.pdf", views.domicile_qr_pdf, name="qr-domicile-pdf"),
    path("qr-codes/zone/<uuid:pk>.pdf", views.zone_qr_pdf, name="qr-zone-pdf"),
    # Page publique d'inscription (prospect) — Étape 9
    path("rejoindre/", views.inscription, name="inscription"),
    # Absences (signalements client traités par l'admin) — Étape 9
    path("absences/", views.absences_liste, name="absences"),
    path("absences/<uuid:pk>/appliquer/", views.absence_appliquer, name="absence-appliquer"),
    path("absences/<uuid:pk>/annuler/", views.absence_annuler, name="absence-annuler"),
]
