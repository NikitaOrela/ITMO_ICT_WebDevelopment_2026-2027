from datetime import timedelta
from html.parser import HTMLParser

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from races.models import Comment, DriverProfile, Heat, Race, Registration, Result

pytestmark = pytest.mark.django_db


class StatusSelectParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_status_select = False
        self.in_option = False
        self.options: list[dict[str, str | None]] = []
        self.labels: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "select" and attributes.get("name") == "status":
            self.in_status_select = True
        elif tag == "option" and self.in_status_select:
            self.options.append(attributes)
            self.labels.append("")
            self.in_option = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "option":
            self.in_option = False
        elif tag == "select":
            self.in_status_select = False

    def handle_data(self, data: str) -> None:
        if self.in_status_select and self.in_option:
            self.labels[-1] += data


@pytest.mark.parametrize("status", ["", "open", "closed"])
def test_status_filter_has_three_selectable_options(
    client: Client, status: str
) -> None:
    response = client.get(reverse("race_list"), {"status": status})
    parser = StatusSelectParser()
    parser.feed(response.content.decode())
    assert [option.get("value") for option in parser.options] == ["", "open", "closed"]
    assert parser.labels == ["Все гонки", "Открыта", "Закрыта"]
    selected = [option["value"] for option in parser.options if "selected" in option]
    assert selected == ([status] if status else [])


def test_guest_reads_all_heats_and_results(
    client: Client, race: Race, heat: Heat, registration: Registration
) -> None:
    Result.objects.create(
        heat=heat, registration=registration, position=1, duration=timedelta(seconds=91)
    )
    Heat.objects.create(
        race=race, title="Квалификация", starts_at=heat.starts_at - timedelta(hours=1)
    )
    response = client.get(reverse("race_detail", args=[race.pk]))
    content = response.content.decode()
    assert response.status_code == 200
    assert "Квалификация" in content and "Финал" in content
    assert "Иван Петров" in content and "0:01:31" in content
    assert "Опыт в годах и класс" in content
    assert "3 лет" not in content
    assert "Изменить гонку" not in content


def test_signup_cannot_grant_staff_role(client: Client, password: str) -> None:
    response = client.post(
        reverse("signup"),
        {
            "username": "new_driver",
            "password1": password,
            "password2": password,
            "is_staff": "1",
            "is_superuser": "1",
        },
    )
    assert response.status_code == 302
    user = User.objects.get(username="new_driver")
    assert not user.is_staff and not user.is_superuser
    assert user.check_password(password)
    assert client.get(reverse("profile")).status_code == 200


def test_signup_help_text_is_plain_readable_text(client: Client) -> None:
    response = client.get(reverse("signup"))
    content = response.content.decode()
    assert response.status_code == 200
    assert "Не менее 8 символов." in content
    assert "&lt;ul&gt;" not in content
    assert "&lt;li&gt;" not in content


def test_login_and_post_logout(client: Client, user: User, password: str) -> None:
    assert client.get(reverse("login")).status_code == 200
    assert (
        client.post(
            reverse("login"), {"username": user.username, "password": password}
        ).status_code
        == 302
    )
    assert client.get(reverse("logout")).status_code == 405
    assert client.get(reverse("profile")).status_code == 200
    assert client.post(reverse("logout")).status_code == 302
    assert client.get(reverse("profile")).status_code == 302


@pytest.mark.parametrize("url", ["/accounts/logout/", "/admin/logout/"])
def test_logout_methods_and_csrf_preserve_session(user: User, url: str) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    assert client.get(url).status_code == 405
    assert client.post(url).status_code == 403
    assert client.get(reverse("profile")).status_code == 200
    token = client.cookies["racing_csrftoken"].value
    assert client.post(url, {"csrfmiddlewaretoken": token}).status_code == 302
    assert client.get(reverse("profile")).status_code == 302


@pytest.mark.parametrize("name", ["profile", "my_registrations"])
def test_guest_redirects_to_login(client: Client, name: str) -> None:
    response = client.get(reverse(name))
    assert response.status_code == 302
    assert "/accounts/login/" in response.url


def test_profile_owner_is_taken_from_session(
    client: Client, user: User, other_user: User
) -> None:
    client.force_login(user)
    response = client.post(
        reverse("profile"),
        {
            "user": other_user.pk,
            "full_name": "Имя",
            "team": "Команда",
            "car_description": "Автомобиль",
            "bio": "О себе",
            "experience_years": 2,
            "driver_class": "amateur",
        },
    )
    assert response.status_code == 302
    assert DriverProfile.objects.get().user == user


def test_registration_owner_and_race_cannot_be_forged(
    client: Client, race: Race, driver: DriverProfile, other_user: User
) -> None:
    client.force_login(driver.user)
    response = client.post(
        reverse("registration_create", args=[race.pk]),
        {
            "race_number": 8,
            "team": "Север",
            "car_description": "Автомобиль",
            "driver": other_user.pk,
            "race": 999,
        },
    )
    assert response.status_code == 302
    registration = Registration.objects.get()
    assert registration.driver == driver and registration.race == race


@pytest.mark.parametrize("name", ["registration_edit", "registration_delete"])
@pytest.mark.parametrize("method", ["get", "post"])
def test_other_user_cannot_change_registration(
    client: Client, registration: Registration, other_user: User, name: str, method: str
) -> None:
    client.force_login(other_user)
    response = getattr(client, method)(
        reverse(name, args=[registration.pk]),
        {"race_number": 18, "team": "Подмена", "car_description": "Подмена"},
    )
    assert response.status_code == 404
    registration.refresh_from_db()
    assert registration.race_number == 7


def test_owner_can_edit_and_post_delete_registration(
    client: Client, registration: Registration
) -> None:
    client.force_login(registration.driver.user)
    assert client.get(reverse("my_registrations")).status_code == 200
    response = client.post(
        reverse("registration_edit", args=[registration.pk]),
        {
            "race_number": 18,
            "team": "Новая команда",
            "car_description": "Новый автомобиль",
        },
    )
    assert response.status_code == 302
    registration.refresh_from_db()
    assert registration.race_number == 18
    assert (
        client.get(reverse("registration_delete", args=[registration.pk])).status_code
        == 200
    )
    assert Registration.objects.filter(pk=registration.pk).exists()
    assert (
        client.post(reverse("registration_delete", args=[registration.pk])).status_code
        == 302
    )
    assert not Registration.objects.filter(pk=registration.pk).exists()


def test_published_result_protects_registration(
    client: Client, registration: Registration, heat: Heat
) -> None:
    Result.objects.create(
        heat=heat, registration=registration, position=1, duration=timedelta(seconds=91)
    )
    client.force_login(registration.driver.user)
    response = client.post(
        reverse("registration_delete", args=[registration.pk]), follow=True
    )
    assert response.status_code == 200
    assert "уже опубликован результат" in response.content.decode()
    assert Registration.objects.filter(pk=registration.pk).exists()


def test_published_number_survives_registration_and_time_edits(
    client: Client, registration: Registration, heat: Heat
) -> None:
    result = Result.objects.create(
        heat=heat, registration=registration, position=1, duration=timedelta(seconds=91)
    )
    client.force_login(registration.driver.user)
    response = client.post(
        reverse("registration_edit", args=[registration.pk]),
        {"race_number": 77, "team": "Клуб", "car_description": "Купе"},
    )
    assert response.status_code == 302
    registration.refresh_from_db()
    assert registration.race_number == 77
    result.refresh_from_db()
    result.duration = timedelta(seconds=90)
    result.save()
    result.refresh_from_db()
    assert result.start_number == 7
    client.logout()
    html = client.get(reverse("race_detail", args=[heat.race_id])).content.decode()
    assert '<td class="number">77</td>' in html
    assert '<td class="position">1</td><td>7</td>' in html
    assert "0:01:30" in html


def test_duplicate_registration_redirects_to_existing(
    client: Client, registration: Registration
) -> None:
    client.force_login(registration.driver.user)
    response = client.post(
        reverse("registration_create", args=[registration.race_id]),
        {"race_number": 99, "team": "Север", "car_description": "Автомобиль"},
    )
    assert response.url == reverse("registration_edit", args=[registration.pk])
    assert Registration.objects.count() == 1


def test_closed_race_rejects_registration(
    client: Client, race: Race, driver: DriverProfile
) -> None:
    race.registration_open = False
    race.save()
    client.force_login(driver.user)
    response = client.post(
        reverse("registration_create", args=[race.pk]),
        {"race_number": 10, "team": "Север", "car_description": "Автомобиль"},
    )
    assert response.status_code == 302
    assert not Registration.objects.exists()


def test_comments_require_login_and_use_session_author(
    client: Client, race: Race, user: User, other_user: User
) -> None:
    url = reverse("comment_create", args=[race.pk])
    payload = {
        "race_date": str(race.date),
        "kind": "racing",
        "rating": 9,
        "text": "<script>alert(1)</script>",
        "author": other_user.pk,
    }
    assert client.post(url, payload).status_code == 302
    assert not Comment.objects.exists()
    client.force_login(user)
    assert client.get(url).status_code == 200
    assert client.post(url, payload).status_code == 302
    assert Comment.objects.get().author == user
    content = client.get(reverse("race_detail", args=[race.pk])).content.decode()
    assert "<script>" not in content
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in content


@pytest.mark.parametrize("rating", [0, 11])
def test_invalid_comment_does_not_save(
    client: Client, race: Race, user: User, rating: int
) -> None:
    client.force_login(user)
    response = client.post(
        reverse("comment_create", args=[race.pk]),
        {
            "race_date": str(race.date),
            "kind": "other",
            "rating": rating,
            "text": "Отзыв",
        },
    )
    assert response.status_code == 200
    assert not Comment.objects.exists()


def test_search_filter_and_pagination_preserve_parameters(
    client: Client, race: Race
) -> None:
    Race.objects.bulk_create(
        [
            Race(
                title=f"Кубок {index}",
                place="Трасса",
                date=race.date,
                registration_open=True,
            )
            for index in range(8)
        ]
    )
    Race.objects.create(
        title="Кубок закрытый",
        place="Трасса",
        date=race.date,
        registration_open=False,
        description="Описание",
    )
    response = client.get(reverse("race_list"), {"q": "Кубок", "status": "open"})
    content = response.content.decode()
    assert response.status_code == 200
    assert "закрытый" not in content
    assert "q=%D0%9A%D1%83%D0%B1%D0%BE%D0%BA" in content
    assert "status=open" in content and "page=2" in content
    second = client.get(
        reverse("race_list"), {"q": "Кубок", "status": "open", "page": 2}
    )
    assert "Кубок 7" in second.content.decode()
    assert client.get(reverse("race_list"), {"page": "invalid"}).status_code == 200


def test_csrf_is_required_for_mutations(user: User) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    assert client.post(reverse("profile"), {}).status_code == 403
    assert client.get(reverse("profile")).status_code == 200
    token = client.cookies["racing_csrftoken"].value
    assert (
        client.post(reverse("logout"), {"csrfmiddlewaretoken": token}).status_code
        == 302
    )


@pytest.mark.parametrize("method", ["get", "post"])
def test_regular_user_cannot_access_any_staff_form(
    client: Client, user: User, race: Race, heat: Heat, method: str
) -> None:
    client.force_login(user)
    for url in [
        reverse("race_create"),
        reverse("race_edit", args=[race.pk]),
        reverse("heat_create", args=[race.pk]),
        reverse("heat_edit", args=[race.pk, heat.pk]),
        reverse("result_create", args=[heat.pk]),
    ]:
        assert getattr(client, method)(url).status_code == 403


def test_staff_manages_race_heat_result_in_client_ui(
    client: Client, staff: User, race: Race, registration: Registration
) -> None:
    client.force_login(staff)
    assert client.get(reverse("race_create")).status_code == 200
    response = client.post(
        reverse("race_edit", args=[race.pk]),
        {
            "title": "Обновлённый кубок",
            "place": race.place,
            "date": str(race.date),
            "description": "Новое описание",
            "registration_open": "on",
        },
    )
    assert response.status_code == 302
    race.refresh_from_db()
    assert race.title == "Обновлённый кубок"
    response = client.post(
        reverse("heat_create", args=[race.pk]),
        {"title": "Финал", "starts_at": "2026-11-10T15:00"},
    )
    assert response.status_code == 302
    heat = Heat.objects.get()
    assert client.get(reverse("result_create", args=[heat.pk])).status_code == 200
    response = client.post(
        reverse("result_create", args=[heat.pk]),
        {
            "registration": registration.pk,
            "position": 1,
            "duration": "00:02:10.500",
            "note": "Финиш",
        },
    )
    assert response.status_code == 302
    result = Result.objects.get()
    assert result.duration == timedelta(seconds=130, milliseconds=500)
    assert (
        client.get(reverse("result_edit", args=[heat.pk, result.pk])).status_code == 200
    )
    content = client.get(reverse("race_detail", args=[race.pk])).content.decode()
    assert "Изменить гонку" in content and "Добавить заезд" in content
    assert "Добавить результат" in content


@pytest.mark.parametrize("published", [False, True])
def test_admin_can_replace_driver_only_before_results(
    admin_client: Client,
    registration: Registration,
    other_driver: DriverProfile,
    heat: Heat,
    published: bool,
) -> None:
    original_driver = registration.driver
    if published:
        second_heat = Heat.objects.create(
            race=heat.race,
            title="Квалификация",
            starts_at=heat.starts_at - timedelta(hours=1),
        )
        for event in (heat, second_heat):
            Result.objects.create(
                heat=event,
                registration=registration,
                position=1,
                duration=timedelta(seconds=90),
            )
    url = reverse("admin:races_registration_change", args=[registration.pk])
    form = admin_client.get(url).context["adminform"].form
    assert ("driver" in form.fields) == (not published)
    response = admin_client.post(
        url,
        {
            "race": registration.race_id,
            "driver": other_driver.pk,
            "race_number": 77,
            "team": registration.team,
            "car_description": registration.car_description,
            "_save": "Сохранить",
        },
    )
    assert response.status_code == 302
    registration.refresh_from_db()
    assert registration.race_number == 77
    assert registration.driver == (original_driver if published else other_driver)
    if published:
        assert (
            Result.objects.filter(
                registration__driver=original_driver, start_number=7
            ).count()
            == 2
        )


def test_admin_rejects_wrong_comment_date(
    admin_client: Client, race: Race, user: User
) -> None:
    response = admin_client.post(
        reverse("admin:races_comment_add"),
        {
            "race": race.pk,
            "author": user.pk,
            "race_date": race.date + timedelta(days=1),
            "text": "Отзыв",
            "kind": "other",
            "rating": 9,
            "_save": "Сохранить",
        },
    )
    assert response.status_code == 200
    assert "race_date" in response.context["adminform"].form.errors
    assert not Comment.objects.exists()


def test_admin_change_pages_render_with_django_templates(
    client: Client, password: str, heat: Heat, registration: Registration
) -> None:
    admin = User.objects.create_superuser(username="admin", password=password)
    result = Result.objects.create(
        heat=heat, registration=registration, duration=timedelta(seconds=90), position=1
    )
    client.force_login(admin)
    index_content = client.get(reverse("admin:index")).content.decode()
    assert 'action="/admin/logout/"' in index_content
    assert 'method="post"' in index_content
    for name, pk in [
        ("admin:races_heat_change", heat.pk),
        ("admin:races_result_change", result.pk),
    ]:
        assert client.get(reverse(name, args=[pk])).status_code == 200
