from django.contrib import admin
from django.contrib.auth.views import LoginView
from django.urls import include, path

from races.views import logout_view

urlpatterns = [
    path("admin/logout/", logout_view),
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        LoginView.as_view(template_name="login.html"),
        name="login",
    ),
    path("accounts/logout/", logout_view, name="logout"),
    path("", include("races.urls")),
]
