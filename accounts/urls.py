from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("nav-stats/", views.nav_stats, name="nav-stats"),
    path("edit/", views.profile_edit, name="profile-edit"),
    path("setup/", views.profile_setup, name="profile-setup"),
    path("onboarding/dismiss/", views.onboarding_dismiss, name="onboarding-dismiss"),
    path("u/games/add/", views.profile_game_add, name="profile-game-add"),
    path("u/games/<int:pk>/update/", views.profile_game_update, name="profile-game-update"),
    path("u/games/<int:pk>/remove/", views.profile_game_remove, name="profile-game-remove"),
    path("<str:username>/followers/", views.followers, name="followers"),
    path("<str:username>/following/", views.following, name="following"),
    path("<str:username>/", views.profile_detail, name="profile-detail"),
    path("accounts/signup/", views.signup, name="signup"),
    path("accounts/google/login/", views.google_login, name="google-login"),
    path("accounts/google/callback/", views.google_callback, name="google-callback"),
    path(
        "accounts/google/confirm/",
        views.google_signup_confirm,
        name="google-signup-confirm",
    ),
    path("u/<str:username>/", views.profile, name="profile"),
]
