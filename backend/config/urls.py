"""Routage racine.

- `/`            : tableau de bord (back-office HTMX, écran vide à l'Étape 1)
- `/admin/`      : admin Django
- `/api/v1/`     : API versionnée (peuplée à partir de l'Étape 2)
- `/api/schema/` : schéma OpenAPI (drf-spectacular)
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenRefreshView

from apps.clients.api.views import AgentEnrolerView, AgentQrPdfView
from apps.comptes.api import EnregistrerAppareilView, ObtenirJetonView
from apps.core.version_api import VersionAppView
from apps.flotte.api import AgentCollecteursView, AgentTricyclesView
from apps.paiements.api import WebhookCamPayView as PaiementsWebhookCamPayView

urlpatterns = [
    # Connexion / déconnexion du back-office (gérants)
    path("", include("apps.comptes.urls")),
    # Tableau de bord du jour + rentabilité (Étape 8)
    path("", include("apps.rapports.urls")),
    # Flotte & réclamations (Étape 8)
    path("", include("apps.flotte.urls")),
    path("", include("apps.reclamations.urls")),
    # Back-office Référentiel (Étape 3)
    path("", include("apps.clients.urls")),
    path("", include("apps.zones.urls")),
    path("", include("apps.tarification.urls")),
    # Back-office live (Étape 5)
    path("", include("apps.collectes.urls")),
    # Paiements espèces (Étape 6)
    path("", include("apps.paiements.urls")),
    # Abonnements : relances / reconquête (Étape 7.6)
    path("", include("apps.abonnements.urls")),
    # Indicateurs du pilote (Étape 6)
    path("", include("apps.pilote.urls")),
    # Centre de notifications back-office (cloche)
    path("", include("apps.notifications.urls")),
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/schema/swagger/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger"),
    # Authentification JWT (personnel et client) — jeton lié au téléphone.
    path("api/v1/auth/token/", ObtenirJetonView.as_view(), name="token-obtenir"),
    path("api/v1/auth/token/rafraichir/", TokenRefreshView.as_view(), name="token-rafraichir"),
    path("api/v1/appareils/", EnregistrerAppareilView.as_view(), name="appareils"),
    # API terrain (Étape 5) : collecteur & superviseur.
    path("api/v1/", include("apps.collectes.api.urls")),
    # API compte client (Étape 7) : /api/v1/moi/…
    path("api/v1/moi/", include("apps.clients.api.urls")),
    # API agent (Étape 9) : enrôlement d'un domicile sur le terrain + fiche QR en PDF
    path("api/v1/agent/enroler/", AgentEnrolerView.as_view(), name="agent-enroler"),
    path("api/v1/agent/domiciles/<uuid:pk>/qr.pdf", AgentQrPdfView.as_view(), name="agent-qr-pdf"),
    # API agent : ajout de tricycles et de collecteurs (cadré à la ville de l'agent)
    path("api/v1/agent/tricycles/", AgentTricyclesView.as_view(), name="agent-tricycles"),
    path("api/v1/agent/collecteurs/", AgentCollecteursView.as_view(), name="agent-collecteurs"),
    # Webhook paiement CamPay (Étape 7).
    path("api/v1/paiements/webhook/campay/", PaiementsWebhookCamPayView.as_view(), name="webhook-campay"),
    # Version-gating des apps mobiles (Étape 9) : public, interrogé au démarrage.
    path("api/v1/app/version/", VersionAppView.as_view(), name="app-version"),
]
