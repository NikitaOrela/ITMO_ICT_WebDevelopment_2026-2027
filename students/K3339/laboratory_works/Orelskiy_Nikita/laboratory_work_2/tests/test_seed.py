from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command

from races.models import Comment, DriverProfile, Heat, Race, Registration, Result

pytestmark = pytest.mark.django_db


def test_seed_demo_is_repeatable_and_preserves_passwords(
    monkeypatch: pytest.MonkeyPatch, password: str
) -> None:
    monkeypatch.setenv("DEMO_PASSWORD", password)
    output = StringIO()
    call_command("seed_demo", stdout=output)
    organizer = User.objects.get(username="organizer")
    assert organizer.is_staff and organizer.is_superuser
    assert organizer.check_password(password)
    previous_password_hash = organizer.password
    call_command("seed_demo", stdout=output)
    organizer.refresh_from_db()
    assert organizer.password == previous_password_hash
    assert User.objects.count() == 4
    assert DriverProfile.objects.count() == 3
    assert Race.objects.count() == 12
    assert Registration.objects.count() == 9
    assert Heat.objects.count() == 2
    assert Result.objects.count() == 6
    assert Comment.objects.count() == 1
    assert password not in output.getvalue()


def test_seed_skips_number_taken_by_another_driver(
    monkeypatch: pytest.MonkeyPatch, password: str, driver: DriverProfile
) -> None:
    monkeypatch.setenv("DEMO_PASSWORD", password)
    output = StringIO()
    call_command("seed_demo", stdout=output)
    race = Race.objects.get(title__endswith="этап 3")
    original = race.registrations.get(race_number=11)
    original.race_number = 99
    original.save()
    manual = Registration.objects.create(
        race=race, driver=driver, race_number=11, team="Клуб", car_description="Купе"
    )
    original.delete()
    call_command("seed_demo", stdout=output)
    assert "Номер 11 занят" in output.getvalue()
    assert race.registrations.get(race_number=11) == manual
    assert not race.registrations.filter(driver=original.driver).exists()


def test_seed_does_not_invent_results_for_manual_entries(
    monkeypatch: pytest.MonkeyPatch, password: str, driver: DriverProfile
) -> None:
    monkeypatch.setenv("DEMO_PASSWORD", password)
    call_command("seed_demo", stdout=StringIO())
    race = Race.objects.get(title__endswith="этап 1")
    manual = Registration.objects.create(
        race=race, driver=driver, race_number=1, team="Клуб", car_description="Купе"
    )
    call_command("seed_demo", stdout=StringIO())
    assert not manual.results.exists()
    assert Result.objects.count() == 6
