from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("", views.panel, name="panel"),
    path("orders/active/", views.active_orders, name="active"),
    path("orders/new/", views.new_order, name="new"),
    path("orders/history/", views.history, name="history"),
    path("orders/<int:pk>/status/", views.change_status, name="status"),
    path("orders/<int:pk>/ticket/", views.ticket, name="ticket"),
]
