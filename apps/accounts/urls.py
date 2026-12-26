from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.Login.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("panel/account/", views.account, name="account"),
    path("panel/account/delete/", views.delete_account, name="delete_account"),
    path("panel/staff/", views.staff_list, name="staff"),
    path("panel/staff/<int:pk>/toggle/", views.staff_toggle, name="staff_toggle"),
    path("panel/staff/<int:pk>/password/", views.staff_password, name="staff_password"),
]
