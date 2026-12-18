from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("start/", views.home, name="home"),
    path("roles/", views.choose_role, name="choose_role"),
    path("roles/<slug:key>/", views.switch_role, name="switch_role"),
]
