from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Race(models.Model):
    title = models.CharField("Название", max_length=120)
    place = models.CharField("Трасса", max_length=120)
    date = models.DateField("Дата гонки")
    description = models.TextField("Описание")
    registration_open = models.BooleanField("Регистрация открыта", default=True)

    class Meta:
        ordering = ["date", "pk"]
        verbose_name = "гонка"
        verbose_name_plural = "гонки"

    def __str__(self) -> str:
        return self.title

    def clean(self) -> None:
        super().clean()
        if self.pk:
            previous_date = (
                Race.objects.filter(pk=self.pk).values_list("date", flat=True).first()
            )
            if previous_date != self.date and (
                self.heats.exists() or self.comments.exists()
            ):
                raise ValidationError(
                    {"date": "Сначала удалите заезды и комментарии со старой датой."}
                )

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class DriverProfile(models.Model):
    class DriverClass(models.TextChoices):
        AMATEUR = "amateur", "Любитель"
        SEMIPRO = "semipro", "Полупрофессионал"
        PRO = "pro", "Профессионал"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="driver_profile",
    )
    full_name = models.CharField("ФИО", max_length=150)
    team = models.CharField("Команда", max_length=100)
    car_description = models.TextField("Описание автомобиля", max_length=1000)
    bio = models.TextField("Описание участника", max_length=1500)
    experience_years = models.PositiveSmallIntegerField(
        "Опыт в годах", validators=[MaxValueValidator(80)]
    )
    driver_class = models.CharField("Класс", max_length=10, choices=DriverClass.choices)

    class Meta:
        ordering = ["full_name", "pk"]
        verbose_name = "гонщик"
        verbose_name_plural = "гонщики"
        constraints = [
            models.CheckConstraint(
                check=models.Q(experience_years__lte=80),
                name="driver_experience_lte_80",
            )
        ]

    def __str__(self) -> str:
        return self.full_name


class Registration(models.Model):
    race = models.ForeignKey(
        Race,
        on_delete=models.CASCADE,
        related_name="registrations",
        verbose_name="Гонка",
    )
    driver = models.ForeignKey(
        DriverProfile,
        on_delete=models.CASCADE,
        related_name="registrations",
        verbose_name="Гонщик",
    )
    race_number = models.PositiveSmallIntegerField(
        "Стартовый номер", validators=[MinValueValidator(1), MaxValueValidator(999)]
    )
    team = models.CharField("Команда на гонку", max_length=100)
    car_description = models.TextField("Автомобиль на гонку", max_length=1000)
    created_at = models.DateTimeField("Дата регистрации", auto_now_add=True)

    class Meta:
        ordering = ["race_number", "pk"]
        verbose_name = "регистрация"
        verbose_name_plural = "регистрации"
        constraints = [
            models.UniqueConstraint(
                fields=["race", "driver"], name="one_driver_per_race"
            ),
            models.UniqueConstraint(
                fields=["race", "race_number"], name="one_number_per_race"
            ),
            models.CheckConstraint(
                check=models.Q(race_number__gte=1, race_number__lte=999),
                name="registration_number_between_1_999",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.race_number} · {self.driver.full_name}"

    def clean(self) -> None:
        super().clean()
        if not self.pk:
            return
        published = (
            Registration.objects.filter(pk=self.pk, results__isnull=False)
            .values("race_id", "driver_id")
            .first()
        )
        if not published:
            return
        if self.race_id != published["race_id"]:
            raise ValidationError(
                {"race": "Нельзя перенести регистрацию с опубликованным результатом."}
            )
        if self.driver_id != published["driver_id"]:
            raise ValidationError("Нельзя менять гонщика после публикации результата.")

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class Heat(models.Model):
    race = models.ForeignKey(
        Race, on_delete=models.CASCADE, related_name="heats", verbose_name="Гонка"
    )
    title = models.CharField("Название заезда", max_length=100)
    starts_at = models.DateTimeField("Время заезда")

    class Meta:
        ordering = ["starts_at", "pk"]
        verbose_name = "заезд"
        verbose_name_plural = "заезды"
        constraints = [
            models.UniqueConstraint(fields=["race", "title"], name="one_heat_title")
        ]

    def clean(self) -> None:
        super().clean()
        if (
            self.pk
            and self.results.exclude(registration__race_id=self.race_id).exists()
        ):
            raise ValidationError(
                {"race": "Нельзя перенести заезд с опубликованным результатом."}
            )
        if self.race_id and self.starts_at:
            starts_at = self.starts_at
            if timezone.is_aware(starts_at):
                starts_at = timezone.localtime(starts_at)
            if starts_at.date() != self.race.date:
                raise ValidationError({"starts_at": "Заезд должен быть в день гонки."})

    def __str__(self) -> str:
        return f"{self.race.title} · {self.title}"

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class Result(models.Model):
    heat = models.ForeignKey(
        Heat, on_delete=models.CASCADE, related_name="results", verbose_name="Заезд"
    )
    registration = models.ForeignKey(
        Registration,
        on_delete=models.PROTECT,
        related_name="results",
        verbose_name="Участник",
    )
    start_number = models.PositiveSmallIntegerField(
        "Номер на старте", editable=False, blank=True
    )
    duration = models.DurationField(
        "Время прохождения", validators=[MinValueValidator(timedelta(milliseconds=1))]
    )
    position = models.PositiveSmallIntegerField(
        "Место", validators=[MinValueValidator(1)]
    )
    note = models.CharField("Примечание", max_length=250, blank=True)

    class Meta:
        ordering = ["position", "pk"]
        verbose_name = "результат"
        verbose_name_plural = "результаты"
        constraints = [
            models.UniqueConstraint(
                fields=["heat", "registration"], name="one_result_per_driver_heat"
            ),
            models.UniqueConstraint(
                fields=["heat", "position"], name="one_heat_position"
            ),
            models.UniqueConstraint(
                fields=["heat", "start_number"], name="one_start_number_per_heat"
            ),
            models.CheckConstraint(
                check=models.Q(position__gte=1), name="result_position_positive"
            ),
            models.CheckConstraint(
                check=models.Q(duration__gt=timedelta(0)),
                name="result_duration_positive",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if not self.heat_id or not self.registration_id:
            return
        if self.heat.race_id != self.registration.race_id:
            raise ValidationError(
                {"registration": "Участник зарегистрирован на другую гонку."}
            )
        previous_number = None
        if self.pk:
            previous_number = (
                Result.objects.filter(
                    pk=self.pk,
                    heat_id=self.heat_id,
                    registration_id=self.registration_id,
                )
                .values_list("start_number", flat=True)
                .first()
            )
        self.start_number = previous_number or self.registration.race_number
        duplicate = Result.objects.filter(
            heat_id=self.heat_id, start_number=self.start_number
        ).exclude(pk=self.pk)
        if duplicate.exists():
            raise ValidationError(
                {"registration": "В этом заезде уже есть результат с таким номером."}
            )

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        name = self.registration.driver.full_name
        return f"{self.start_number} · {name} · место {self.position}"


class Comment(models.Model):
    class Kind(models.TextChoices):
        COOPERATION = "cooperation", "Вопрос о сотрудничестве"
        RACING = "racing", "Вопрос о гонках"
        OTHER = "other", "Иное"

    race = models.ForeignKey(
        Race, on_delete=models.CASCADE, related_name="comments", verbose_name="Гонка"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Автор"
    )
    race_date = models.DateField("Дата заезда")
    text = models.TextField("Комментарий", max_length=3000)
    kind = models.CharField("Тип комментария", max_length=15, choices=Kind.choices)
    rating = models.PositiveSmallIntegerField(
        "Рейтинг", validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    created_at = models.DateTimeField("Добавлен", auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "комментарий"
        verbose_name_plural = "комментарии"
        constraints = [
            models.CheckConstraint(
                check=models.Q(rating__gte=1, rating__lte=10),
                name="comment_rating_between_1_10",
            )
        ]

    def clean(self) -> None:
        super().clean()
        if self.race_id and self.race_date and self.race_date != self.race.date:
            raise ValidationError({"race_date": "Укажите дату выбранной гонки."})

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.author} · {self.race.title}"
