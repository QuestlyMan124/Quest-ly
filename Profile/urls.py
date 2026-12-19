from django.urls import path

from . import views


urlpatterns = [
    path("", views.profile, name="profile"),
    path("following/", views.following, name="following"),
    path("friends/", views.friends, name="friends"),
    path("follow/<str:username>/", views.toggle_follow, name="toggle_follow"),
    path("edit/", views.edit_character, name="edit_character"),
    path("settings/", views.account_settings, name="account_settings"),
    path(
        "settings/enable-login-alerts/",
        views.enable_login_alerts,
        name="enable_login_alerts",
    ),
    path("streak/", views.streak, name="streak"),
    path("achievements/", views.achievements, name="achievements"),
    path("leaderboard/", views.leaderboard, name="leaderboard"),
    path("user/<str:username>/achievements/", views.achievements, name="user_achievements"),
    path("user/<str:username>/", views.profile, name="user_profile"),
]