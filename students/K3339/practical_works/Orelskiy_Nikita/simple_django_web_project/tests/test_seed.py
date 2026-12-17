from io import StringIO

import pytest
from django.core.management import call_command
from django.test import Client

from project_first_app.models import Car, CarOwner, DrivingLicense, Ownership


@pytest.mark.django_db
def test_seed_uses_forms_and_is_repeatable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRACTICE_ADMIN_PASSWORD", "Synthetic-seed-pass-2026")
    output = StringIO()
    call_command("seed_practice", stdout=output)
    call_command("seed_practice", stdout=output)
    assert CarOwner.objects.filter(username__startswith="practice_owner_").count() == 8
    assert Car.objects.count() == 10
    assert Ownership.objects.count() == 6
    assert DrivingLicense.objects.count() == 2
    for number in (1, 2):
        owner = CarOwner.objects.get(username=f"practice_owner_{number}")
        assert owner.cars.distinct().count() == 3
    assert "Synthetic-seed-pass-2026" not in output.getvalue()


@pytest.mark.django_db(transaction=True, reset_sequences=True)
def test_first_owner_page_after_initial_seed(client: Client) -> None:
    call_command("seed_practice", stdout=StringIO())
    admin = CarOwner.objects.get(username="practice_admin")
    client.force_login(admin)
    page = client.get("/owner/1", follow=True)
    assert page.status_code == 200
    assert page.context["owner"].username == "practice_owner_1"
    assert "Андрей Иванов" in page.content.decode()
    for number in ("DEMO001", "DEMO002", "DEMO003"):
        assert number in page.content.decode()
    assert page.context["owner"].ownerships.count() == 3
    new_owner = CarOwner.objects.create_user(username="next_owner")
    assert new_owner.pk > CarOwner.objects.get(username="practice_owner_8").pk


@pytest.mark.django_db(transaction=True, reset_sequences=True)
def test_seed_preserves_existing_owner_ids(client: Client) -> None:
    admin = CarOwner.objects.create_superuser(username="practice_admin")
    owner = CarOwner.objects.create_user(
        username="practice_owner_1", first_name="Андрей", last_name="Иванов"
    )
    call_command("seed_practice", stdout=StringIO())
    admin.refresh_from_db()
    assert admin.username == "practice_admin" and admin.pk == 1
    assert CarOwner.objects.get(username=owner.username).pk == owner.pk == 2
    client.force_login(admin)
    assert client.get("/owner/1/").context["owner"] == admin
    assert client.get("/owner/2/").context["owner"] == owner
    assert owner.ownerships.count() == 3
