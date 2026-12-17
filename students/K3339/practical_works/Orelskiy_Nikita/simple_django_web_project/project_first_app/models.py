from typing import cast

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import DEFAULT_DB_ALIAS, models, transaction
from django.db.models import F, Q
from django.urls import reverse


class CarOwner(AbstractUser):
    first_name = models.CharField("Имя", max_length=30)
    last_name = models.CharField("Фамилия", max_length=30)
    birth_date = models.DateTimeField("Дата рождения", null=True, blank=True)
    passport_number = models.CharField("Номер паспорта", max_length=20, blank=True)
    home_address = models.CharField("Домашний адрес", max_length=250, blank=True)
    nationality = models.CharField("Национальность", max_length=80, blank=True)

    class Meta:
        ordering = ["last_name", "first_name", "pk"]
        verbose_name = "Автовладелец"
        verbose_name_plural = "Автовладельцы"

    def __str__(self) -> str:
        return self.get_full_name() or self.username

    def get_absolute_url(self) -> str:
        return reverse("owner-detail", kwargs={"owner_id": self.pk})


class Car(models.Model):
    registration_number = models.CharField("Государственный номер", max_length=15)
    brand = models.CharField("Марка", max_length=20)
    model_name = models.CharField("Модель", max_length=20)
    color = models.CharField("Цвет", max_length=30, null=True, blank=True)
    owners = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="Ownership", related_name="cars"
    )

    class Meta:
        ordering = ["brand", "model_name", "pk"]
        verbose_name = "Автомобиль"
        verbose_name_plural = "Автомобили"
        constraints = [
            models.UniqueConstraint(
                fields=["registration_number"], name="unique_car_registration"
            )
        ]

    def __str__(self) -> str:
        return f"{self.brand} {self.model_name}, {self.registration_number}"

    def get_absolute_url(self) -> str:
        return reverse("car-detail", kwargs={"pk": self.pk})


class Ownership(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Владелец",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="ownerships",
    )
    car = models.ForeignKey(
        Car,
        verbose_name="Автомобиль",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="ownerships",
    )
    start_date = models.DateTimeField("Начало владения", null=True, blank=True)
    end_date = models.DateTimeField("Окончание владения", null=True, blank=True)

    class Meta:
        ordering = ["start_date", "pk"]
        verbose_name = "Владение"
        verbose_name_plural = "Владения"
        constraints = [
            models.CheckConstraint(
                check=Q(start_date__isnull=True)
                | Q(end_date__isnull=True)
                | Q(end_date__gt=F("start_date")),
                name="ownership_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return f"{self.owner} · {self.car}"

    def clean(self) -> None:
        super().clean()
        if self.start_date and self.end_date and self.end_date <= self.start_date:
            raise ValidationError(
                {"end_date": "Окончание должно быть позже начала владения."}
            )
        if self.car_id is None:
            return
        conflicts = Ownership.objects.filter(car_id=self.car_id).exclude(pk=self.pk)
        if self.start_date is not None:
            conflicts = conflicts.filter(
                Q(end_date__isnull=True) | Q(end_date__gt=self.start_date)
            )
        if self.end_date is not None:
            conflicts = conflicts.filter(
                Q(start_date__isnull=True) | Q(start_date__lt=self.end_date)
            )
        if conflicts.exists():
            raise ValidationError("Период пересекается с другим владением автомобилем.")

    def save(self, *args: object, **kwargs: object) -> None:
        using = cast(str, kwargs.get("using") or self._state.db or DEFAULT_DB_ALIAS)
        with transaction.atomic(using=using):
            if self.car_id is not None:
                Car.objects.using(using).select_for_update().get(pk=self.car_id)
            self.full_clean()
            super().save(*args, **kwargs)


class DrivingLicense(models.Model):
    class Category(models.TextChoices):
        A = "A", "A"
        A1 = "A1", "A1"
        B = "B", "B"
        B1 = "B1", "B1"
        BE = "BE", "BE"
        C = "C", "C"
        C1 = "C1", "C1"
        CE = "CE", "CE"
        D = "D", "D"
        D1 = "D1", "D1"
        DE = "DE", "DE"
        M = "M", "M"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Владелец",
        on_delete=models.CASCADE,
        related_name="driving_licenses",
    )
    number = models.CharField("Номер удостоверения", max_length=10)
    license_type = models.CharField("Тип", max_length=10, choices=Category.choices)
    issued_at = models.DateTimeField("Дата выдачи")

    class Meta:
        ordering = ["number", "pk"]
        verbose_name = "Водительское удостоверение"
        verbose_name_plural = "Водительские удостоверения"

    def __str__(self) -> str:
        return f"{self.number} ({self.license_type})"
