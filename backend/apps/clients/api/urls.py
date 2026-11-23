from django.urls import path

from apps.clients.api import views

app_name = "clients_api"

urlpatterns = [
    path("qr/resoudre/", views.ResoudreQrView.as_view(), name="qr-resoudre"),
    path("domiciles/", views.MesDomicilesView.as_view(), name="domiciles"),
    path("domiciles/<uuid:pk>/programme/", views.ProgrammeDomicileView.as_view(), name="programme"),
    path("domiciles/<uuid:pk>/qr.pdf", views.MonQrPdfView.as_view(), name="qr-pdf"),
    path("paiements/", views.HistoriquePaiementsView.as_view(), name="paiements"),
    path("paiements/<str:reference>/", views.StatutPaiementView.as_view(), name="paiement-statut"),
    path("renouveler/", views.RenouvelerView.as_view(), name="renouveler"),
    path("reclamations/", views.ReclamationsView.as_view(), name="reclamations"),
    path("absences/", views.AbsencesView.as_view(), name="absences"),
    path("telephone/", views.TelephoneView.as_view(), name="telephone"),
    path("telephone/code/", views.TelephoneCodeView.as_view(), name="telephone-code"),
    path("telephone/verifier/", views.TelephoneVerifierView.as_view(), name="telephone-verifier"),
    path("inscription/", views.InscriptionView.as_view(), name="inscription"),
]
