from django.urls import path

from . import views

app_name = "restaurants"

urlpatterns = [
    path("settings/", views.restaurant_settings, name="settings"),
    path("screens/", views.screens, name="screens"),
    path("screens/<int:pk>/toggle/", views.screen_toggle, name="screen_toggle"),
    path("screens/<int:pk>/new-key/", views.screen_new_key, name="screen_new_key"),
]
