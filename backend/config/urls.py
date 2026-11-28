"""Routage racine.

- `/`            : SERVI PAR NGINX — interface client (SPA Ionic/React `mobile-client`).
                   Django n'a pas de route à la racine ; le front est la page d'accueil.
- `/gestion/`    : back-office des gérants (tableau de bord HTMX, référentiel, flotte…)
- `/admin/`      : admin Django
- `/api/v1/`     : API versionnée (utilisée par le SPA client et les apps terrain)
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
from apps.gaz.api.urls import client_patterns as gaz_client_patterns
from apps.gaz.api.urls import livreur_patterns as gaz_livreur_patterns
from apps.paiements.api import WebhookCamPayView as PaiementsWebhookCamPayView

urlpatterns = [
    # Connexion / déconnexion du back-office (gérants)
    path("gestion/", include("apps.comptes.urls")),
    # Tableau de bord du jour + rentabilité (Étape 8)
    path("gestion/", include("apps.rapports.urls")),
    # Flotte & réclamations (Étape 8)
    path("gestion/", include("apps.flotte.urls")),
    path("gestion/", include("apps.reclamations.urls")),
    # Back-office Référentiel (Étape 3)
    path("gestion/", include("apps.clients.urls")),
    path("gestion/", include("apps.zones.urls")),
    path("gestion/", include("apps.tarification.urls")),
    # Back-office live (Étape 5)
    path("gestion/", include("apps.collectes.urls")),
    # Paiements espèces (Étape 6)
    path("gestion/", include("apps.paiements.urls")),
    # Abonnements : relances / reconquête (Étape 7.6)
    path("gestion/", include("apps.abonnements.urls")),
    # Indicateurs du pilote (Étape 6)
    path("gestion/", include("apps.pilote.urls")),
    # Centre de notifications back-office (cloche)
    path("gestion/", include("apps.notifications.urls")),
    # Back-office gaz (gérants : dépôts partenaires, stock, supervision des commandes)
    path("gestion/", include("apps.gaz.urls")),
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
    # API gaz : commandes du client (sous /moi/gaz/) et file du livreur (sous /livreur/)
    path("api/v1/moi/gaz/", include((gaz_client_patterns, "gaz_client"))),
    path("api/v1/livreur/", include((gaz_livreur_patterns, "gaz_livreur"))),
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
