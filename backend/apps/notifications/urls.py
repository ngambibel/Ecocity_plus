from django.urls import path

from apps.notifications import views

app_name = "notifications_web"

urlpatterns = [
    path("notifications/", views.liste, name="liste"),
    path("notifications/<uuid:pk>/lue/", views.marquer_lue, name="marquer-lue"),
    path("notifications/tout-lu/", views.tout_marquer_lu, name="tout-lu"),
]
