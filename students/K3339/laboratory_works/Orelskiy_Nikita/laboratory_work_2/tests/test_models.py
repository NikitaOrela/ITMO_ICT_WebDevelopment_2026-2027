from datetime import date, timedelta

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from races.forms import CommentForm, DriverProfileForm, HeatForm, ResultForm
from races.models import Comment, DriverProfile, Heat, Race, Registration, Result

pytestmark = pytest.mark.django_db


def test_registration_has_unique_driver_per_race(registration: Registration) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Registration.objects.bulk_create(
            [
                Registration(
                    race=registration.race,
                    driver=registration.driver,
                    race_number=8,
                    team="Команда",
                    car_description="Автомобиль",
                )
            ]
        )


def test_registration_number_is_unique(
    registration: Registration, other_user: User
) -> None:
    driver = DriverProfile.objects.create(
        user=other_user, full_name="Другой гонщик", experience_years=1
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Registration.objects.bulk_create(
            [
                Registration(
                    race=registration.race,
                    driver=driver,
                    race_number=registration.race_number,
                    team="Команда",
                    car_description="Автомобиль",
                )
            ]
        )


@pytest.mark.parametrize("number", [0, 1000])
def test_registration_number_database_bounds(
    registration: Registration, number: int
) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Registration.objects.filter(pk=registration.pk).update(race_number=number)


@pytest.mark.parametrize("rating", [0, 11])
def test_rating_database_bounds(race: Race, user: User, rating: int) -> None:
    comment = Comment(
        race=race,
        author=user,
        race_date=race.date,
        text="Текст",
        kind="other",
        rating=rating,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Comment.objects.bulk_create([comment])


@pytest.mark.parametrize("existing", [False, True])
def test_comment_save_requires_race_date(
    race: Race, user: User, existing: bool
) -> None:
    comment = Comment(
        race=race,
        author=user,
        race_date=race.date,
        text="Отзыв",
        kind="other",
        rating=9,
    )
    if existing:
        comment.save()
    comment.race_date += timedelta(days=2)
    with pytest.raises(ValidationError) as error:
        comment.save()
    assert "race_date" in error.value.message_dict
    if existing:
        comment.refresh_from_db()
        assert comment.race_date == race.date
    else:
        assert not Comment.objects.exists()


def test_result_prevents_replacing_driver(
    registration: Registration, other_driver: DriverProfile, heat: Heat
) -> None:
    result = Result.objects.create(
        heat=heat, registration=registration, position=1, duration=timedelta(seconds=90)
    )
    original_driver = registration.driver
    registration.driver = other_driver
    with pytest.raises(ValidationError, match="гонщика"):
        registration.save()
    result.refresh_from_db()
    assert result.registration.driver == original_driver


def test_result_rejects_registration_from_another_race(
    heat: Heat, registration: Registration
) -> None:
    another = Race.objects.create(
        title="Другая", place="Трасса", date=date(2026, 11, 10), description="Описание"
    )
    registration.race = another
    registration.save()
    result = Result(
        heat=heat, registration=registration, duration=timedelta(minutes=2), position=1
    )
    with pytest.raises(ValidationError, match="другую гонку"):
        result.save()


def test_result_unique_per_driver_and_heat(
    heat: Heat, registration: Registration
) -> None:
    Result.objects.create(
        heat=heat, registration=registration, duration=timedelta(minutes=2), position=1
    )
    with pytest.raises(ValidationError):
        Result.objects.create(
            heat=heat,
            registration=registration,
            duration=timedelta(minutes=3),
            position=2,
        )


def test_start_number_is_reserved_only_in_its_heat(
    heat: Heat, registration: Registration, other_user: User
) -> None:
    Result.objects.create(
        heat=heat, registration=registration, duration=timedelta(seconds=90), position=1
    )
    registration.race_number = 77
    registration.save()
    driver = DriverProfile.objects.create(
        user=other_user, full_name="Другой гонщик", experience_years=1
    )
    entry = Registration.objects.create(
        race=registration.race,
        driver=driver,
        race_number=7,
        team="Клуб",
        car_description="Купе",
    )
    data = {"registration": entry.pk, "position": 2, "duration": "00:01:40"}
    form = ResultForm(data, instance=Result(heat=heat))
    assert not form.is_valid()
    assert "таким номером" in form.errors["registration"][0]
    other_heat = Heat.objects.create(
        race=heat.race,
        title="Второй заезд",
        starts_at=heat.starts_at + timedelta(hours=1),
    )
    form = ResultForm(data, instance=Result(heat=other_heat))
    assert form.is_valid()
    assert form.save().start_number == 7


@pytest.mark.parametrize("seconds", [0, -1])
def test_result_duration_is_positive(
    heat: Heat, registration: Registration, seconds: int
) -> None:
    with pytest.raises(ValidationError):
        Result.objects.create(
            heat=heat,
            registration=registration,
            duration=timedelta(seconds=seconds),
            position=1,
        )


def test_result_database_checks_cannot_be_bypassed_by_update(
    heat: Heat, registration: Registration
) -> None:
    result = Result.objects.create(
        heat=heat, registration=registration, duration=timedelta(seconds=90), position=1
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Result.objects.filter(pk=result.pk).update(duration=timedelta(0))


def test_heat_start_must_match_race_date(race: Race) -> None:
    form = HeatForm(
        {"title": "Финал", "starts_at": "2026-11-11T12:00"}, instance=Heat(race=race)
    )
    assert not form.is_valid()
    assert "starts_at" in form.errors


def test_comment_date_and_kind_are_validated(race: Race, user: User) -> None:
    form = CommentForm(
        {"race_date": "2026-11-11", "kind": "invalid", "rating": 10, "text": "Отзыв"},
        instance=Comment(race=race, author=user),
    )
    assert not form.is_valid()
    assert "race_date" in form.errors
    assert "kind" in form.errors


def test_profile_experience_is_validated(driver: DriverProfile) -> None:
    form = DriverProfileForm(
        {
            "full_name": "Гонщик",
            "team": "Север",
            "car_description": "Автомобиль",
            "bio": "О себе",
            "experience_years": 81,
            "driver_class": "amateur",
        },
        instance=driver,
    )
    assert not form.is_valid()
    assert "experience_years" in form.errors


def test_result_form_limits_registration_choices(
    heat: Heat, registration: Registration
) -> None:
    another = Race.objects.create(
        title="Другая", place="Трасса", date=heat.race.date, description="Описание"
    )
    registration.race = another
    registration.save()
    form = ResultForm(
        {"registration": registration.pk, "position": 1, "duration": "00:02:00"},
        instance=Result(heat=heat),
    )
    assert not form.is_valid()
    assert "registration" in form.errors


def test_published_result_prevents_moving_related_entities(
    heat: Heat, registration: Registration
) -> None:
    Result.objects.create(
        heat=heat, registration=registration, duration=timedelta(minutes=2), position=1
    )
    another = Race.objects.create(
        title="Другая", place="Трасса", date=heat.race.date, description="Описание"
    )
    registration.race = another
    with pytest.raises(ValidationError, match="перенести регистрацию"):
        registration.clean()
    heat.race = another
    with pytest.raises(ValidationError, match="перенести заезд"):
        heat.clean()


def test_race_date_cannot_change_under_existing_heats(race: Race, heat: Heat) -> None:
    race.date = date(2026, 11, 11)
    with pytest.raises(ValidationError, match="Сначала удалите"):
        race.clean()


def test_normal_save_cannot_change_race_date_under_heat(race: Race, heat: Heat) -> None:
    original_date = race.date
    race.date += timedelta(days=1)
    with pytest.raises(ValidationError):
        race.save()
    race.refresh_from_db()
    assert race.date == original_date


def test_normal_save_cannot_move_heat_with_result(
    heat: Heat, registration: Registration
) -> None:
    result = Result.objects.create(
        heat=heat, registration=registration, duration=timedelta(seconds=90), position=1
    )
    other = Race.objects.create(
        title="Другая", place="Трасса", date=heat.race.date, description="Описание"
    )
    heat.race = other
    with pytest.raises(ValidationError):
        heat.save()
    result.refresh_from_db()
    assert result.heat.race_id == result.registration.race_id


def test_normal_save_cannot_move_registration_with_result(
    heat: Heat, registration: Registration
) -> None:
    result = Result.objects.create(
        heat=heat, registration=registration, duration=timedelta(seconds=90), position=1
    )
    other = Race.objects.create(
        title="Другая", place="Трасса", date=heat.race.date, description="Описание"
    )
    registration.race = other
    with pytest.raises(ValidationError):
        registration.save()
    result.refresh_from_db()
    assert result.heat.race_id == result.registration.race_id
