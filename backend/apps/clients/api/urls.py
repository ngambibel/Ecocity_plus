from django.urls import path

from apps.clients.api import views

app_name = "clients_api"

urlpatterns = [
    path("qr/resoudre/", views.ResoudreQrView.as_view(), name="qr-resoudre"),
]
