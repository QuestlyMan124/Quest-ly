# CoreStructures/urls.py
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", auth_views.LoginView.as_view(template_name="login.html"), name="login"),
    path("register/", views.choose_user_type, name="register"),
    path("register/form/", views.register_view, name="register_form"),
    path("logout/", views.logout_confirm, name="logout"),
    path("parents/", views.parents_page, name="parents_page"),
    path("family/classes/", views.family_classes, name="family_classes"),
    path(
        "family/children/<str:username>/",
        views.family_child_detail,
        name="family_child_detail",
    ),
    path("family/requests/", views.family_requests, name="family_requests"),
    path(
        "family/requests/<int:link_id>/respond/",
        views.respond_to_parent_request,
        name="respond_to_parent_request",
    ),
    path(
        "parents/children/<int:link_id>/social/",
        views.manage_child_social,
        name="manage_child_social",
    ),
    path(
        "parents/classes/<int:class_id>/tasks/add/",
        views.add_family_class_task,
        name="add_family_class_task",
    ),
]
