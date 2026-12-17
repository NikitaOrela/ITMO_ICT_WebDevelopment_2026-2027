import os
from datetime import datetime, time, timedelta
from getpass import getpass

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from races.models import Comment, DriverProfile, Heat, Race, Registration, Result


class Command(BaseCommand):
    help = "Добавляет учебные гонки и демонстрационные учётные записи."

    @transaction.atomic
    def handle(self, *args: object, **options: object) -> None:
        password = os.environ.get("DEMO_PASSWORD") or getpass("Пароль демо-аккаунтов: ")
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        organizer, created = User.objects.get_or_create(username="organizer")
        if created:
            organizer.is_staff = True
            organizer.is_superuser = True
            organizer.set_password(password)
            organizer.save()
        profiles = []
        demo_drivers = [
            (
                "driver_one",
                "Алексей Соколов",
                "Север",
                "Mazda MX-5, 2.0 л",
                3,
                "amateur",
            ),
            (
                "driver_two",
                "Мария Волкова",
                "Балтика",
                "Subaru BRZ, 2.4 л",
                5,
                "semipro",
            ),
            ("driver_three", "Илья Орлов", "Нева", "Toyota GR86, 2.4 л", 7, "pro"),
        ]
        for username, full_name, team, car, experience, driver_class in demo_drivers:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(password)
                user.save()
            profile, _ = DriverProfile.objects.get_or_create(
                user=user,
                defaults={
                    "full_name": full_name,
                    "team": team,
                    "car_description": car,
                    "bio": "Участвует в любительских кольцевых соревнованиях.",
                    "experience_years": experience,
                    "driver_class": driver_class,
                },
            )
            profiles.append(profile)
        first_race = None
        for index in range(12):
            race, _ = Race.objects.get_or_create(
                title=f"Кубок Северной столицы · этап {index + 1}",
                defaults={
                    "place": [
                        "Игора Драйв",
                        "Невское кольцо",
                        "Автодром Санкт-Петербург",
                    ][index % 3],
                    "date": timezone.localdate() + timedelta(days=(index - 2) * 7),
                    "description": "Кольцевая гонка для участников "
                    "городских автоклубов. "
                    "В программе квалификация и финальный заезд.",
                    "registration_open": index >= 2,
                },
            )
            if index == 0:
                first_race = race
            if index in {0, 2, 3}:
                for number, profile in enumerate(profiles, start=11):
                    occupied = race.registrations.filter(race_number=number).exclude(
                        driver=profile
                    )
                    if occupied.exists():
                        self.stdout.write(
                            f"{race.title}. Номер {number} занят. Заявка пропущена."
                        )
                        continue
                    Registration.objects.get_or_create(
                        race=race,
                        driver=profile,
                        defaults={
                            "race_number": number,
                            "team": profile.team,
                            "car_description": profile.car_description,
                        },
                    )
        for heat_index, title in enumerate(["Квалификация", "Финал"]):
            heat, created = Heat.objects.get_or_create(
                race=first_race,
                title=title,
                defaults={
                    "starts_at": timezone.make_aware(
                        datetime.combine(first_race.date, time(11 + heat_index * 2))
                    )
                },
            )
            if not created:
                continue
            entries = first_race.registrations.filter(driver__in=profiles)
            for position, registration in enumerate(entries, start=1):
                Result.objects.get_or_create(
                    heat=heat,
                    registration=registration,
                    defaults={
                        "position": position,
                        "duration": timedelta(
                            minutes=2,
                            seconds=8 + position * 3 + heat_index,
                            milliseconds=140,
                        ),
                        "note": "Заезд завершён",
                    },
                )
        Comment.objects.get_or_create(
            race=first_race,
            author=profiles[0].user,
            text="Спасибо за организацию. Где можно посмотреть расписание тренировок?",
            defaults={"race_date": first_race.date, "kind": "racing", "rating": 9},
        )
        self.stdout.write(
            self.style.SUCCESS(
                "Учебные данные добавлены. "
                "Существующие учётные записи и пароли сохранены."
            )
        )
