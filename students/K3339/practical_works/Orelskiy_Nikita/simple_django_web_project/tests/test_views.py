import pytest
from django.conf import settings
from django.test import Client
from django.urls import reverse

from project_first_app.models import Car, CarOwner


@pytest.mark.django_db
def test_owner_list_and_detail_show_new_attributes(
    staff_client: Client, owner: CarOwner
) -> None:
    listing = staff_client.get(reverse("owner-list"))
    detail = staff_client.get(owner.get_absolute_url())
    assert listing.context["owners"].count() == 2
    for response in (listing, detail):
        assert response.status_code == 200
        text = response.content.decode()
        assert owner.passport_number in text
        assert owner.home_address in text
        assert owner.nationality in text
    assert staff_client.get(reverse("owner-detail", args=[99999])).status_code == 404


@pytest.mark.django_db
def test_personal_data_hidden_from_anonymous_and_other_owner(
    client: Client, owner: CarOwner
) -> None:
    assert client.get(reverse("owner-list")).status_code == 302
    assert client.get(owner.get_absolute_url()).status_code == 302
    other = CarOwner.objects.create_user(username="stranger")
    client.force_login(other)
    assert client.get(reverse("owner-list")).status_code == 403
    assert client.get(owner.get_absolute_url()).status_code == 403
    assert client.get(other.get_absolute_url()).status_code == 200


@pytest.mark.django_db
def test_registration_hashes_password_and_ignores_privilege_injection(
    client: Client,
) -> None:
    response = client.post(
        reverse("owner-create"),
        {
            "username": "new_owner",
            "first_name": "Новый",
            "last_name": "Владелец",
            "passport_number": "DEMO-NEW",
            "home_address": "Учебный адрес",
            "nationality": "Учебная запись",
            "password1": "Synthetic-form-pass-2026",
            "password2": "Synthetic-form-pass-2026",
            "is_staff": "on",
            "is_superuser": "on",
        },
    )
    assert response.status_code == 302
    user = CarOwner.objects.get(username="new_owner")
    assert user.check_password("Synthetic-form-pass-2026")
    assert user.password != "Synthetic-form-pass-2026"
    assert not user.is_staff
    assert not user.is_superuser
    assert user.passport_number == "DEMO-NEW"


@pytest.mark.django_db
def test_invalid_registration_keeps_database_unchanged(client: Client) -> None:
    response = client.post(reverse("owner-create"), {"username": "invalid"})
    assert response.status_code == 200
    assert not CarOwner.objects.filter(username="invalid").exists()
    assert "passport_number" in response.context["form"].errors


@pytest.mark.django_db
def test_car_list_detail_create_update_delete(staff_client: Client) -> None:
    response = staff_client.post(
        reverse("car-create"),
        {
            "registration_number": "test002",
            "brand": "Kia",
            "model_name": "Rio",
            "color": "Красный",
        },
    )
    assert response.status_code == 302
    car = Car.objects.get(registration_number="TEST002")
    assert staff_client.get(reverse("car-list")).status_code == 200
    detail = staff_client.get(car.get_absolute_url())
    assert detail.status_code == 200
    assert "Kia" in detail.content.decode()
    response = staff_client.post(
        reverse("car-update", args=[car.pk]),
        {
            "registration_number": "TEST002",
            "brand": "Kia",
            "model_name": "Rio",
            "color": "Синий",
        },
    )
    assert response.status_code == 302
    car.refresh_from_db()
    assert car.color == "Синий"
    delete_url = reverse("car-delete", args=[car.pk])
    assert staff_client.get(delete_url).status_code == 200
    assert Car.objects.filter(pk=car.pk).exists()
    assert staff_client.delete(delete_url).status_code == 405
    assert staff_client.post(delete_url).status_code == 302
    assert not Car.objects.filter(pk=car.pk).exists()


@pytest.mark.django_db
def test_regular_user_cannot_mutate_car(
    client: Client, owner: CarOwner, car: Car
) -> None:
    client.force_login(owner)
    for url in (
        reverse("car-create"),
        reverse("car-update", args=[car.pk]),
        reverse("car-delete", args=[car.pk]),
    ):
        assert client.get(url).status_code == 403
        assert client.post(url, {"brand": "Changed"}).status_code == 403
    car.refresh_from_db()
    assert car.brand == "Toyota"


@pytest.mark.django_db
def test_post_without_csrf_rejected(staff: CarOwner, car: Car) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(staff)
    assert client.post(reverse("car-delete", args=[car.pk])).status_code == 403
    assert client.post(reverse("owner-create"), {}).status_code == 403
    assert Car.objects.filter(pk=car.pk).exists()


@pytest.mark.django_db
def test_output_is_escaped_and_security_headers_present(
    staff_client: Client, owner: CarOwner
) -> None:
    owner.home_address = '<script>alert("xss")</script>'
    owner.save()
    response = staff_client.get(owner.get_absolute_url())
    body = response.content.decode()
    assert owner.home_address not in body
    assert "&lt;script&gt;" in body
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]


@pytest.mark.django_db
def test_unknown_car_returns_404(client: Client) -> None:
    assert client.get(reverse("car-detail", args=[999999])).status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("logout_name", ["logout", "admin:logout"])
def test_logout_requires_post_with_csrf_and_preserves_session_on_get(
    staff: CarOwner, logout_name: str
) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(staff)
    logout_url = reverse(logout_name)
    if logout_name == "admin:logout":
        admin_page = client.get(reverse("admin:index"))
        assert admin_page.status_code == 200
        assert f'action="{logout_url}"' in admin_page.content.decode()
    assert client.get(logout_url).status_code == 405
    assert client.session["_auth_user_id"] == str(staff.pk)
    assert client.post(logout_url).status_code == 403
    assert client.session["_auth_user_id"] == str(staff.pk)
    assert client.get(reverse("car-create")).status_code == 200
    token = client.cookies[settings.CSRF_COOKIE_NAME].value
    response = client.post(logout_url, {"csrfmiddlewaretoken": token})
    assert response.status_code == 302
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_duplicate_car_number_is_a_form_error_in_site_and_admin(
    staff_client: Client, car: Car
) -> None:
    payload = {
        "registration_number": car.registration_number.lower(),
        "brand": "Kia",
        "model_name": "Rio",
        "color": "Синий",
    }
    response = staff_client.post(reverse("car-create"), payload)
    assert response.status_code == 200
    assert "registration_number" in response.context["form"].errors
    response = staff_client.post(reverse("admin:project_first_app_car_add"), payload)
    assert response.status_code == 200
    assert "registration_number" in response.context["adminform"].form.errors
    assert Car.objects.count() == 1
