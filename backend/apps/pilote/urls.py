from django.urls import path

from apps.pilote import views

app_name = "pilote_web"

urlpatterns = [
    path("pilote/", views.pilote, name="tableau"),
]
