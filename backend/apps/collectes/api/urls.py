from django.urls import path

from apps.collectes.api import views

app_name = "collectes_api"

urlpatterns = [
    path("ma-tournee/", views.MaTourneeView.as_view(), name="ma-tournee"),
    path("passages/", views.PassageView.as_view(), name="passages"),
    path("incidents/", views.IncidentView.as_view(), name="incidents"),
    path("prise-service/", views.PriseServiceView.as_view(), name="prise-service"),
    path("cloturer-service/", views.CloturerServiceView.as_view(), name="cloturer-service"),
    path("decisions-absence/", views.DecisionsAbsenceListView.as_view(), name="decisions-absence"),
    path("decisions-absence/<uuid:pk>/decider/", views.DeciderAbsenceView.as_view(), name="decider-absence"),
]
