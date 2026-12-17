from django.urls import path

from . import views

urlpatterns = [
    path("", views.CarListView.as_view(), name="car-list"),
    path("owners/", views.owner_list, name="owner-list"),
    path("owner/create/", views.owner_create, name="owner-create"),
    path("owner/<int:owner_id>/", views.owner_detail, name="owner-detail"),
    path("car/create/", views.CarCreateView.as_view(), name="car-create"),
    path("car/<int:pk>/", views.CarDetailView.as_view(), name="car-detail"),
    path("car/<int:pk>/update/", views.CarUpdateView.as_view(), name="car-update"),
    path("car/<int:pk>/delete/", views.CarDeleteView.as_view(), name="car-delete"),
]
