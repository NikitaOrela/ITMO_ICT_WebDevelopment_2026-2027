from datetime import datetime, timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from project_first_app.models import Car, CarOwner, DrivingLicense, Ownership


def moment(day: int) -> datetime:
    return timezone.make_aware(datetime(2025, 1, day, 12))


@pytest.mark.django_db
def test_through_relation_retains_ownership_dates(owner: CarOwner, car: Car) -> None:
    record = Ownership.objects.create(
        owner=owner, car=car, start_date=moment(1), end_date=moment(5)
    )
    assert list(car.owners.all()) == [owner]
    assert list(owner.cars.all()) == [car]
    record.refresh_from_db()
    assert record.start_date == moment(1)
    assert record.end_date == moment(5)


@pytest.mark.django_db
def test_overlapping_owners_rejected_but_adjacent_period_allowed(
    owner: CarOwner, car: Car
) -> None:
    other = CarOwner.objects.create_user(username="second_owner")
    Ownership.objects.create(
        owner=owner, car=car, start_date=moment(1), end_date=moment(10)
    )
    with pytest.raises(ValidationError, match="пересекается"):
        Ownership.objects.create(
            owner=other, car=car, start_date=moment(5), end_date=moment(15)
        )
    Ownership.objects.create(
        owner=other, car=car, start_date=moment(10), end_date=moment(15)
    )
    assert car.ownerships.count() == 2


@pytest.mark.django_db
def test_open_ended_ownership_prevents_future_overlap(
    owner: CarOwner, car: Car
) -> None:
    Ownership.objects.create(owner=owner, car=car, start_date=moment(1))
    with pytest.raises(ValidationError, match="пересекается"):
        Ownership.objects.create(owner=owner, car=car, start_date=moment(20))


@pytest.mark.django_db
def test_ownership_update_excludes_itself(owner: CarOwner, car: Car) -> None:
    record = Ownership.objects.create(
        owner=owner, car=car, start_date=moment(1), end_date=moment(10)
    )
    record.end_date = moment(15)
    record.save()
    assert Ownership.objects.count() == 1


@pytest.mark.django_db
def test_reverse_dates_rejected_by_model_and_database(
    owner: CarOwner, car: Car
) -> None:
    with pytest.raises(ValidationError):
        Ownership.objects.create(
            owner=owner, car=car, start_date=moment(10), end_date=moment(1)
        )
    record = Ownership.objects.create(
        owner=owner, car=car, start_date=moment(1), end_date=moment(10)
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Ownership.objects.filter(pk=record.pk).update(end_date=moment(1) - timedelta(1))


@pytest.mark.django_db
def test_license_category_validation(owner: CarOwner) -> None:
    license = DrivingLicense(
        owner=owner, number="DEMO001", license_type="UNKNOWN", issued_at=moment(1)
    )
    with pytest.raises(ValidationError):
        license.full_clean()
    license.license_type = DrivingLicense.Category.B
    license.full_clean()
    license.save()
    assert owner.driving_licenses.get().license_type == "B"


@pytest.mark.django_db
def test_registered_plate_unique_at_database_level(car: Car) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Car.objects.create(
            registration_number=car.registration_number, brand="Kia", model_name="Rio"
        )
