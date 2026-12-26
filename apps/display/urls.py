from django.urls import path

from . import views

app_name = "display"

urlpatterns = [
    path("<str:key>/", views.board, name="board"),
    path("<str:key>/numbers/", views.board_numbers, name="numbers"),
]
