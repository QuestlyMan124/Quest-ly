from django.urls import path
from . import views

urlpatterns = [
    path("", views.class_list, name="class_list"),
    path("", views.class_list, name="classes"),
    path("study-help/", views.study_help, name="study_help"),
    path(
        "courses/<slug:course_slug>/notify/",
        views.join_course_waitlist,
        name="join_course_waitlist",
    ),
    path("add/<int:class_id>/", views.add_class, name="add_class"),
    path("remove/<int:class_id>/", views.remove_class, name="remove_class"),
    path("<int:class_id>/delete/", views.delete_class, name="delete_class"),
    path(
        "<int:class_id>/members/search/",
        views.search_class_members,
        name="search_class_members",
    ),
    path(
        "<int:class_id>/members/add/",
        views.add_class_member,
        name="add_class_member",
    ),
    path(
        "<int:class_id>/members/remove/",
        views.remove_class_member,
        name="remove_class_member",
    ),
    path("manage/", views.manage_classes, name="manage_classes"),
    path("create/", views.create_class, name="create_class"),
    path("<int:class_id>/game/<int:task_id>/", views.class_game, name="class_game"),
    path("<int:class_id>/activities/", views.class_activities, name="class_activities"),
    path("<int:class_id>/", views.class_detail, name="class_detail"),
    path("<int:class_id>/path-items/", views.create_path_item, name="create_path_item"),
    path("<int:class_id>/path-order/", views.reorder_path_items, name="reorder_path_items"),
    path(
        "<int:class_id>/path-items/<int:task_id>/delete/",
        views.delete_path_item,
        name="delete_path_item",
    ),
    path("<int:class_id>/about/", views.class_about, name="class_about"),
    path("<int:class_id>/future/", views.class_future, name="class_future"),
    path("<int:class_id>/members/", views.class_members_page, name="class_members"),
    path("task/<int:task_id>/", views.task_detail, name="task_detail"),
]