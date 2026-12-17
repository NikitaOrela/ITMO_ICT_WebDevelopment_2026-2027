from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from .forms import CarForm, OwnerCreationForm
from .models import Car, CarOwner


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("car-list")


@login_required
@permission_required("project_first_app.view_carowner", raise_exception=True)
@require_http_methods(["GET", "HEAD"])
def owner_list(request: HttpRequest) -> HttpResponse:
    owners = CarOwner.objects.all()
    return render(request, "owner_list.html", {"owners": owners})


@login_required
@require_http_methods(["GET", "HEAD"])
def owner_detail(request: HttpRequest, owner_id: int) -> HttpResponse:
    if request.user.pk != owner_id and not request.user.has_perm(
        "project_first_app.view_carowner"
    ):
        raise PermissionDenied
    owner = get_object_or_404(
        CarOwner.objects.prefetch_related("ownerships__car", "driving_licenses"),
        pk=owner_id,
    )
    return render(request, "owner.html", {"owner": owner})


@require_http_methods(["GET", "POST"])
def owner_create(request: HttpRequest) -> HttpResponse:
    form = OwnerCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        owner = form.save()
        if not request.user.is_authenticated:
            login(request, owner)
        if request.user.has_perm("project_first_app.view_carowner"):
            return redirect(owner)
        return redirect("car-list")
    return render(request, "owner_form.html", {"form": form})


class CarListView(ListView):
    model = Car
    template_name = "car_list.html"
    context_object_name = "cars"


class CarDetailView(DetailView):
    model = Car
    template_name = "car_detail.html"
    queryset = Car.objects.prefetch_related("ownerships__owner")


class CarCreateView(PermissionRequiredMixin, CreateView):
    model = Car
    form_class = CarForm
    template_name = "car_form.html"
    permission_required = "project_first_app.add_car"
    http_method_names = ["get", "post", "head", "options"]


class CarUpdateView(PermissionRequiredMixin, UpdateView):
    model = Car
    form_class = CarForm
    template_name = "car_form.html"
    permission_required = "project_first_app.change_car"
    http_method_names = ["get", "post", "head", "options"]


class CarDeleteView(PermissionRequiredMixin, DeleteView):
    model = Car
    template_name = "car_confirm_delete.html"
    permission_required = "project_first_app.delete_car"
    success_url = reverse_lazy("car-list")
    http_method_names = ["get", "post", "head", "options"]
