from django.urls import path

from . import views

urlpatterns = [
    path("", views.race_list, name="race_list"),
    path("races/<int:pk>/", views.race_detail, name="race_detail"),
    path("accounts/signup/", views.signup, name="signup"),
    path("profile/", views.profile, name="profile"),
    path("my-registrations/", views.my_registrations, name="my_registrations"),
    path(
        "races/<int:race_id>/register/",
        views.registration_create,
        name="registration_create",
    ),
    path(
        "registrations/<int:pk>/edit/",
        views.registration_edit,
        name="registration_edit",
    ),
    path(
        "registrations/<int:pk>/delete/",
        views.registration_delete,
        name="registration_delete",
    ),
    path("races/<int:race_id>/comment/", views.comment_create, name="comment_create"),
    path("staff/races/new/", views.race_edit, name="race_create"),
    path("staff/races/<int:pk>/edit/", views.race_edit, name="race_edit"),
    path("staff/races/<int:race_id>/heats/new/", views.heat_edit, name="heat_create"),
    path(
        "staff/races/<int:race_id>/heats/<int:pk>/edit/",
        views.heat_edit,
        name="heat_edit",
    ),
    path(
        "staff/heats/<int:heat_id>/results/new/",
        views.result_edit,
        name="result_create",
    ),
    path(
        "staff/heats/<int:heat_id>/results/<int:pk>/edit/",
        views.result_edit,
        name="result_edit",
    ),
]
