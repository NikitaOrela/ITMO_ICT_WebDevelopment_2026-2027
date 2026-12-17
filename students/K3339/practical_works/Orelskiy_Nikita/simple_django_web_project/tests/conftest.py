import pytest
from django.test import Client

from project_first_app.models import Car, CarOwner


@pytest.fixture
def owner(db: None) -> CarOwner:
    return CarOwner.objects.create_user(
        username="test_owner",
        first_name="Тестовый",
        last_name="Владелец",
        passport_number="DEMO-TEST",
        home_address="Тестовый адрес",
        nationality="Тестовая запись",
    )


@pytest.fixture
def staff(db: None) -> CarOwner:
    return CarOwner.objects.create_superuser(
        username="test_admin", password="Synthetic-admin-pass-2026"
    )


@pytest.fixture
def staff_client(client: Client, staff: CarOwner) -> Client:
    client.force_login(staff)
    return client


@pytest.fixture
def car(db: None) -> Car:
    return Car.objects.create(
        registration_number="TEST001", brand="Toyota", model_name="Camry", color="Белый"
    )
