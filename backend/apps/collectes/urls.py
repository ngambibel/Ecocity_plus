from django.urls import path

from apps.collectes import views

app_name = "collectes_web"

urlpatterns = [
    path("tournees/", views.tournees_liste, name="tournees"),
    path("tournees/<uuid:pk>/", views.tournee_live, name="tournee-live"),
    path("tournees/<uuid:pk>/affecter/", views.tournee_affecter, name="tournee-affecter"),
    path("passages/<uuid:pk>/photo/", views.passage_photo, name="passage-photo"),
    path("decisions/", views.decisions_liste, name="decisions"),
    path("decisions/<uuid:pk>/trancher/", views.decision_trancher, name="decision-trancher"),
]
