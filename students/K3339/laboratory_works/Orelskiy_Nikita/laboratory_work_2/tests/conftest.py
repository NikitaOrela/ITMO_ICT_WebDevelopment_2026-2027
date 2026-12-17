from datetime import date, datetime
from secrets import token_urlsafe

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from races.models import DriverProfile, Heat, Race, Registration


@pytest.fixture
def password() -> str:
    return token_urlsafe(24)


@pytest.fixture
def user(password: str) -> User:
    return User.objects.create_user(username="racer", password=password)


@pytest.fixture
def other_user(password: str) -> User:
    return User.objects.create_user(username="other", password=password)


@pytest.fixture
def staff(password: str) -> User:
    return User.objects.create_user(username="staff", password=password, is_staff=True)


@pytest.fixture
def race() -> Race:
    return Race.objects.create(
        title="Осенний кубок",
        place="Игора Драйв",
        date=date(2026, 11, 10),
        description="Учебная гонка",
    )


@pytest.fixture
def driver(user: User) -> DriverProfile:
    return DriverProfile.objects.create(
        user=user,
        full_name="Иван Петров",
        team="Север",
        car_description="Mazda MX-5",
        bio="Участник городского клуба",
        experience_years=3,
        driver_class="amateur",
    )


@pytest.fixture
def other_driver(other_user: User) -> DriverProfile:
    return DriverProfile.objects.create(
        user=other_user,
        full_name="Антон Кузнецов",
        team="Балтика",
        car_description="Subaru BRZ",
        bio="Пилот клуба.",
        experience_years=1,
        driver_class="amateur",
    )


@pytest.fixture
def registration(race: Race, driver: DriverProfile) -> Registration:
    return Registration.objects.create(
        race=race,
        driver=driver,
        race_number=7,
        team=driver.team,
        car_description=driver.car_description,
    )


@pytest.fixture
def heat(race: Race) -> Heat:
    return Heat.objects.create(
        race=race,
        title="Финал",
        starts_at=timezone.make_aware(datetime(2026, 11, 10, 12)),
    )
