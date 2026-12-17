import os
import secrets

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test import Client
from django.urls import reverse

from project_first_app.models import Car, CarOwner, DrivingLicense, Ownership


class Command(BaseCommand):
    help = "Добавляет вымышленные данные практик через формы admin, FBV и CBV."

    def handle(self, *args: str, **options: object) -> None:
        password = os.environ.get("PRACTICE_ADMIN_PASSWORD") or secrets.token_urlsafe(
            24
        )
        admin, created = CarOwner.objects.get_or_create(
            username="practice_admin",
            defaults={
                "pk": None if CarOwner.objects.exists() else 0,
                "is_staff": True,
                "is_superuser": True,
                "first_name": "Учебный",
                "last_name": "Администратор",
            },
        )
        if not created and not (admin.is_staff and admin.is_superuser):
            raise CommandError("Имя practice_admin занято обычной учётной записью.")
        admin.set_password(password)
        admin.save()
        client = Client(enforce_csrf_checks=True, HTTP_HOST="localhost")

        def post_form(url: str, data: dict[str, str]) -> None:
            page = client.get(url)
            if page.status_code != 200:
                raise CommandError(f"Форма {url} вернула HTTP {page.status_code}.")
            payload = dict(data)
            payload["csrfmiddlewaretoken"] = client.cookies[
                settings.CSRF_COOKIE_NAME
            ].value
            response = client.post(url, payload)
            if response.status_code not in (302, 303):
                context = getattr(response, "context_data", None) or {}
                admin_form = context.get("adminform")
                form = admin_form.form if admin_form else context.get("form")
                fields = ", ".join(form.errors) if form is not None else "неизвестно"
                raise CommandError(
                    f"Форма {url} не сохранилась, HTTP {response.status_code}. "
                    f"Поля с ошибками: {fields}."
                )

        post_form(
            reverse("admin:login"),
            {"username": admin.username, "password": password, "next": "/admin/"},
        )
        if client.get(reverse("admin:index")).status_code != 200:
            raise CommandError("Не удалось войти в панель администратора.")

        names = [
            ("Андрей", "Иванов"),
            ("Мария", "Петрова"),
            ("Илья", "Соколов"),
            ("Анна", "Волкова"),
            ("Дмитрий", "Смирнов"),
            ("Ольга", "Лебедева"),
            ("Максим", "Орлов"),
            ("Елена", "Морозова"),
        ]
        for number, (first_name, last_name) in enumerate(names, 1):
            username = f"practice_owner_{number}"
            if CarOwner.objects.filter(username=username).exists():
                continue
            payload = {
                "username": username,
                "first_name": first_name,
                "last_name": last_name,
                "birth_date_0": f"199{number}-04-12",
                "birth_date_1": "12:00:00",
                "birth_date": f"199{number}-04-12T12:00",
                "email": f"owner{number}@example.test",
                "passport_number": f"DEMO-{number:04}",
                "home_address": f"Учебный город, улица Примерная, дом {number}",
                "nationality": "Учебная запись",
                "password1": password,
                "password2": password,
                "_save": "Сохранить",
            }
            url = (
                reverse("admin:project_first_app_carowner_add")
                if number <= 5
                else reverse("owner-create")
            )
            post_form(url, payload)

        cars = [
            ("Toyota", "Camry", "Белый"),
            ("Kia", "Rio", "Красный"),
            ("Skoda", "Octavia", "Серый"),
            ("Lada", "Vesta", "Синий"),
            ("Hyundai", "Solaris", "Чёрный"),
            ("Renault", "Logan", "Белый"),
            ("Volkswagen", "Polo", "Серебристый"),
            ("Ford", "Focus", "Зелёный"),
            ("Nissan", "Qashqai", "Синий"),
            ("Mazda", "3", "Красный"),
        ]
        for number, (brand, model_name, color) in enumerate(cars, 1):
            registration_number = f"DEMO{number:03}"
            if Car.objects.filter(registration_number=registration_number).exists():
                continue
            url = (
                reverse("admin:project_first_app_car_add")
                if number <= 7
                else reverse("car-create")
            )
            post_form(
                url,
                {
                    "registration_number": registration_number,
                    "brand": brand,
                    "model_name": model_name,
                    "color": color,
                    "_save": "Сохранить",
                },
            )

        for owner_number, car_numbers, start, end in (
            (1, (1, 2, 3), "2023-01-01", "2024-01-01"),
            (2, (2, 3, 4), "2024-01-01", "2025-01-01"),
        ):
            owner = CarOwner.objects.get(username=f"practice_owner_{owner_number}")
            for car_number in car_numbers:
                car = Car.objects.get(registration_number=f"DEMO{car_number:03}")
                if Ownership.objects.filter(owner=owner, car=car).exists():
                    continue
                post_form(
                    reverse("admin:project_first_app_ownership_add"),
                    {
                        "owner": str(owner.pk),
                        "car": str(car.pk),
                        "start_date_0": start,
                        "start_date_1": "12:00:00",
                        "end_date_0": end,
                        "end_date_1": "12:00:00",
                        "_save": "Сохранить",
                    },
                )
            license_number = f"D{owner_number:09}"
            if not DrivingLicense.objects.filter(number=license_number).exists():
                post_form(
                    reverse("admin:project_first_app_drivinglicense_add"),
                    {
                        "owner": str(owner.pk),
                        "number": license_number,
                        "license_type": "B",
                        "issued_at_0": "2020-06-01",
                        "issued_at_1": "12:00:00",
                        "_save": "Сохранить",
                    },
                )
        self.stdout.write(
            "Демо через формы с CSRF: 8 владельцев, 10 автомобилей, "
            "6 владений, 2 удостоверения. Учётная запись practice_admin."
        )
