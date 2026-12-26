from django.urls import path

from . import views

app_name = "tracking"

urlpatterns = [
    path("<str:token>/", views.order_page, name="order"),
    path("<str:token>/status/", views.order_status, name="status"),
]
