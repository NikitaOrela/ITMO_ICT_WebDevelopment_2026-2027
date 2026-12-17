from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from project_first_app.views import logout_view

urlpatterns = [
    path("admin/logout/", logout_view),
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", logout_view, name="logout"),
    path("", include("project_first_app.urls")),
]
