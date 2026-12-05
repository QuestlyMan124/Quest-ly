from django.urls import path

from . import views

urlpatterns = [
    path("", views.games, name="games"),
    path("letter-sounds/", views.letter_sounds, name="letter_sounds"),
    path("<int:game_id>/race/", views.race, name="race"),
]