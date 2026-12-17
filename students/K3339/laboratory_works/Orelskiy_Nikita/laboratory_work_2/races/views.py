from functools import wraps
from typing import Callable

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q
from django.db.models.deletion import ProtectedError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from .forms import (
    CommentForm,
    DriverProfileForm,
    HeatForm,
    RaceForm,
    RegistrationForm,
    ResultForm,
    SignupForm,
)
from .models import Comment, DriverProfile, Heat, Race, Registration, Result


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("race_list")


def staff_required(view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    @wraps(view)
    @login_required
    def wrapped(request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapped


def race_list(request: HttpRequest) -> HttpResponse:
    query = request.GET.get("q", "").strip()[:120]
    status = request.GET.get("status", "")
    races = Race.objects.all()
    if query:
        races = races.filter(Q(title__icontains=query) | Q(place__icontains=query))
    if status in {"open", "closed"}:
        races = races.filter(registration_open=status == "open")
    page = Paginator(races, 6).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "race_list.html",
        {
            "page": page,
            "q": query,
            "status": status,
            "query_string": params.urlencode(),
        },
    )


def race_detail(request: HttpRequest, pk: int) -> HttpResponse:
    race = get_object_or_404(Race, pk=pk)
    registration = None
    if request.user.is_authenticated:
        registration = race.registrations.filter(driver__user=request.user).first()
    heats = race.heats.prefetch_related(
        Prefetch(
            "results",
            queryset=Result.objects.select_related("registration__driver"),
        )
    )
    return render(
        request,
        "race_detail.html",
        {
            "race": race,
            "registration": registration,
            "registrations": race.registrations.select_related("driver"),
            "heats": heats,
            "comments": race.comments.select_related("author"),
        },
    )


@require_http_methods(["GET", "POST"])
def signup(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("profile")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Учётная запись создана. Заполните профиль гонщика.")
        return redirect("profile")
    return render(
        request,
        "form.html",
        {
            "form": form,
            "title": "Регистрация пользователя",
            "submit": "Создать аккаунт",
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def profile(request: HttpRequest) -> HttpResponse:
    driver = DriverProfile.objects.filter(user=request.user).first()
    form = DriverProfileForm(request.POST or None, instance=driver)
    if request.method == "POST" and form.is_valid():
        driver = form.save(commit=False)
        driver.user = request.user
        driver.save()
        messages.success(request, "Профиль сохранён.")
        return redirect("my_registrations")
    return render(
        request,
        "form.html",
        {"form": form, "title": "Профиль гонщика", "submit": "Сохранить профиль"},
    )


@login_required
def my_registrations(request: HttpRequest) -> HttpResponse:
    registrations = Registration.objects.filter(
        driver__user=request.user
    ).select_related("race", "driver")
    return render(request, "my_registrations.html", {"registrations": registrations})


@login_required
@require_http_methods(["GET", "POST"])
def registration_create(request: HttpRequest, race_id: int) -> HttpResponse:
    race = get_object_or_404(Race, pk=race_id)
    if not race.registration_open:
        messages.error(request, "Регистрация на эту гонку закрыта.")
        return redirect("race_detail", pk=race.pk)
    driver = DriverProfile.objects.filter(user=request.user).first()
    if driver is None:
        messages.info(request, "Сначала заполните профиль гонщика.")
        return redirect("profile")
    existing = Registration.objects.filter(race=race, driver=driver).first()
    if existing:
        messages.info(request, "Вы уже зарегистрированы на эту гонку.")
        return redirect("registration_edit", pk=existing.pk)
    registration = Registration(
        race=race,
        driver=driver,
        team=driver.team,
        car_description=driver.car_description,
    )
    form = RegistrationForm(request.POST or None, instance=registration)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except (IntegrityError, ValidationError):
            form.add_error(None, "Номер или регистрация уже заняты. Обновите страницу.")
        else:
            messages.success(request, "Вы зарегистрированы на гонку.")
            return redirect("race_detail", pk=race.pk)
    return render(
        request,
        "form.html",
        {
            "form": form,
            "title": f"Регистрация на гонку «{race.title}»",
            "submit": "Зарегистрироваться",
            "back_url": reverse("race_detail", args=[race.pk]),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def registration_edit(request: HttpRequest, pk: int) -> HttpResponse:
    registration = get_object_or_404(
        Registration.objects.select_related("race", "driver"),
        pk=pk,
        driver__user=request.user,
    )
    form = RegistrationForm(request.POST or None, instance=registration)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except (IntegrityError, ValidationError):
            form.add_error(None, "Стартовый номер уже занят.")
        else:
            messages.success(request, "Регистрация изменена.")
            return redirect("race_detail", pk=registration.race_id)
    return render(
        request,
        "form.html",
        {"form": form, "title": "Изменение регистрации", "submit": "Сохранить"},
    )


@login_required
@require_http_methods(["GET", "POST"])
def registration_delete(request: HttpRequest, pk: int) -> HttpResponse:
    registration = get_object_or_404(Registration, pk=pk, driver__user=request.user)
    if request.method == "POST":
        try:
            registration.delete()
        except ProtectedError:
            messages.error(
                request,
                "Для этой регистрации уже опубликован результат. "
                "Удалить её можно после удаления результата администратором.",
            )
        else:
            messages.success(request, "Регистрация удалена.")
        return redirect("my_registrations")
    return render(request, "registration_delete.html", {"registration": registration})


@login_required
@require_http_methods(["GET", "POST"])
def comment_create(request: HttpRequest, race_id: int) -> HttpResponse:
    race = get_object_or_404(Race, pk=race_id)
    comment = Comment(race=race, author=request.user, race_date=race.date)
    form = CommentForm(request.POST or None, instance=comment)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Комментарий добавлен.")
        return redirect("race_detail", pk=race.pk)
    return render(
        request,
        "form.html",
        {"form": form, "title": "Новый комментарий", "submit": "Опубликовать"},
    )


@staff_required
@require_http_methods(["GET", "POST"])
def race_edit(request: HttpRequest, pk: int | None = None) -> HttpResponse:
    race = get_object_or_404(Race, pk=pk) if pk is not None else None
    form = RaceForm(request.POST or None, instance=race)
    if request.method == "POST" and form.is_valid():
        race = form.save()
        messages.success(request, "Гонка сохранена.")
        return redirect("race_detail", pk=race.pk)
    return render(
        request,
        "form.html",
        {"form": form, "title": "Параметры гонки", "submit": "Сохранить гонку"},
    )


@staff_required
@require_http_methods(["GET", "POST"])
def heat_edit(
    request: HttpRequest, race_id: int, pk: int | None = None
) -> HttpResponse:
    race = get_object_or_404(Race, pk=race_id)
    heat = get_object_or_404(Heat, pk=pk, race=race) if pk else Heat(race=race)
    form = HeatForm(request.POST or None, instance=heat)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except (IntegrityError, ValidationError):
            form.add_error(None, "Заезд с таким названием уже существует.")
        else:
            messages.success(request, "Заезд сохранён.")
            return redirect("race_detail", pk=race.pk)
    return render(
        request,
        "form.html",
        {"form": form, "title": "Параметры заезда", "submit": "Сохранить заезд"},
    )


@staff_required
@require_http_methods(["GET", "POST"])
def result_edit(
    request: HttpRequest, heat_id: int, pk: int | None = None
) -> HttpResponse:
    heat = get_object_or_404(Heat, pk=heat_id)
    result = get_object_or_404(Result, pk=pk, heat=heat) if pk else Result(heat=heat)
    form = ResultForm(request.POST or None, instance=result)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except (IntegrityError, ValidationError):
            form.add_error(None, "Результат или место уже заняты. Проверьте данные.")
        else:
            messages.success(request, "Результат сохранён.")
            return redirect("race_detail", pk=heat.race_id)
    return render(
        request,
        "form.html",
        {"form": form, "title": "Результат заезда", "submit": "Сохранить результат"},
    )
