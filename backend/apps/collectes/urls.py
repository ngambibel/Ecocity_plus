from django.urls import path

from apps.collectes import views

app_name = "collectes_web"

urlpatterns = [
    path("tournees/", views.tournees_liste, name="tournees"),
    path("tournees/<uuid:pk>/", views.tournee_live, name="tournee-live"),
    path("decisions/", views.decisions_liste, name="decisions"),
    path("decisions/<uuid:pk>/trancher/", views.decision_trancher, name="decision-trancher"),
]
