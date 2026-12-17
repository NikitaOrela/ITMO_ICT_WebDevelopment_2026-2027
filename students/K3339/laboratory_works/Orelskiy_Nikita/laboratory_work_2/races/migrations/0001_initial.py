import datetime

import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Race",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("title", models.CharField(max_length=120, verbose_name="Название")),
                ("place", models.CharField(max_length=120, verbose_name="Трасса")),
                ("date", models.DateField(verbose_name="Дата гонки")),
                ("description", models.TextField(verbose_name="Описание")),
                (
                    "registration_open",
                    models.BooleanField(
                        default=True, verbose_name="Регистрация открыта"
                    ),
                ),
            ],
            options={
                "verbose_name": "гонка",
                "verbose_name_plural": "гонки",
                "ordering": ["date", "pk"],
            },
        ),
        migrations.CreateModel(
            name="DriverProfile",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("full_name", models.CharField(max_length=150, verbose_name="ФИО")),
                ("team", models.CharField(max_length=100, verbose_name="Команда")),
                (
                    "car_description",
                    models.TextField(
                        max_length=1000, verbose_name="Описание автомобиля"
                    ),
                ),
                (
                    "bio",
                    models.TextField(
                        max_length=1500, verbose_name="Описание участника"
                    ),
                ),
                (
                    "experience_years",
                    models.PositiveSmallIntegerField(
                        validators=[django.core.validators.MaxValueValidator(80)],
                        verbose_name="Опыт в годах",
                    ),
                ),
                (
                    "driver_class",
                    models.CharField(
                        choices=[
                            ("amateur", "Любитель"),
                            ("semipro", "Полупрофессионал"),
                            ("pro", "Профессионал"),
                        ],
                        max_length=10,
                        verbose_name="Класс",
                    ),
                ),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="driver_profile",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "гонщик",
                "verbose_name_plural": "гонщики",
                "ordering": ["full_name", "pk"],
            },
        ),
        migrations.CreateModel(
            name="Heat",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "title",
                    models.CharField(max_length=100, verbose_name="Название заезда"),
                ),
                ("starts_at", models.DateTimeField(verbose_name="Время заезда")),
                (
                    "race",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="heats",
                        to="races.race",
                        verbose_name="Гонка",
                    ),
                ),
            ],
            options={
                "verbose_name": "заезд",
                "verbose_name_plural": "заезды",
                "ordering": ["starts_at", "pk"],
            },
        ),
        migrations.CreateModel(
            name="Comment",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("race_date", models.DateField(verbose_name="Дата заезда")),
                ("text", models.TextField(max_length=3000, verbose_name="Комментарий")),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("cooperation", "Вопрос о сотрудничестве"),
                            ("racing", "Вопрос о гонках"),
                            ("other", "Иное"),
                        ],
                        max_length=15,
                        verbose_name="Тип комментария",
                    ),
                ),
                (
                    "rating",
                    models.PositiveSmallIntegerField(
                        validators=[
                            django.core.validators.MinValueValidator(1),
                            django.core.validators.MaxValueValidator(10),
                        ],
                        verbose_name="Рейтинг",
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True, verbose_name="Добавлен"),
                ),
                (
                    "author",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Автор",
                    ),
                ),
                (
                    "race",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="comments",
                        to="races.race",
                        verbose_name="Гонка",
                    ),
                ),
            ],
            options={
                "verbose_name": "комментарий",
                "verbose_name_plural": "комментарии",
                "ordering": ["-created_at", "-pk"],
            },
        ),
        migrations.CreateModel(
            name="Registration",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "race_number",
                    models.PositiveSmallIntegerField(
                        validators=[
                            django.core.validators.MinValueValidator(1),
                            django.core.validators.MaxValueValidator(999),
                        ],
                        verbose_name="Стартовый номер",
                    ),
                ),
                (
                    "team",
                    models.CharField(max_length=100, verbose_name="Команда на гонку"),
                ),
                (
                    "car_description",
                    models.TextField(
                        max_length=1000, verbose_name="Автомобиль на гонку"
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        auto_now_add=True, verbose_name="Дата регистрации"
                    ),
                ),
                (
                    "driver",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="registrations",
                        to="races.driverprofile",
                        verbose_name="Гонщик",
                    ),
                ),
                (
                    "race",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="registrations",
                        to="races.race",
                        verbose_name="Гонка",
                    ),
                ),
            ],
            options={
                "verbose_name": "регистрация",
                "verbose_name_plural": "регистрации",
                "ordering": ["race_number", "pk"],
            },
        ),
        migrations.CreateModel(
            name="Result",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "duration",
                    models.DurationField(
                        validators=[
                            django.core.validators.MinValueValidator(
                                datetime.timedelta(microseconds=1000)
                            )
                        ],
                        verbose_name="Время прохождения",
                    ),
                ),
                (
                    "position",
                    models.PositiveSmallIntegerField(
                        validators=[django.core.validators.MinValueValidator(1)],
                        verbose_name="Место",
                    ),
                ),
                (
                    "note",
                    models.CharField(
                        blank=True, max_length=250, verbose_name="Примечание"
                    ),
                ),
                (
                    "heat",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="results",
                        to="races.heat",
                        verbose_name="Заезд",
                    ),
                ),
                (
                    "registration",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="results",
                        to="races.registration",
                        verbose_name="Участник",
                    ),
                ),
            ],
            options={
                "verbose_name": "результат",
                "verbose_name_plural": "результаты",
                "ordering": ["position", "pk"],
            },
        ),
        migrations.AddConstraint(
            model_name="driverprofile",
            constraint=models.CheckConstraint(
                check=models.Q(("experience_years__lte", 80)),
                name="driver_experience_lte_80",
            ),
        ),
        migrations.AddConstraint(
            model_name="heat",
            constraint=models.UniqueConstraint(
                fields=("race", "title"), name="one_heat_title"
            ),
        ),
        migrations.AddConstraint(
            model_name="comment",
            constraint=models.CheckConstraint(
                check=models.Q(("rating__gte", 1), ("rating__lte", 10)),
                name="comment_rating_between_1_10",
            ),
        ),
        migrations.AddConstraint(
            model_name="registration",
            constraint=models.UniqueConstraint(
                fields=("race", "driver"), name="one_driver_per_race"
            ),
        ),
        migrations.AddConstraint(
            model_name="registration",
            constraint=models.UniqueConstraint(
                fields=("race", "race_number"), name="one_number_per_race"
            ),
        ),
        migrations.AddConstraint(
            model_name="registration",
            constraint=models.CheckConstraint(
                check=models.Q(("race_number__gte", 1), ("race_number__lte", 999)),
                name="registration_number_between_1_999",
            ),
        ),
        migrations.AddConstraint(
            model_name="result",
            constraint=models.UniqueConstraint(
                fields=("heat", "registration"), name="one_result_per_driver_heat"
            ),
        ),
        migrations.AddConstraint(
            model_name="result",
            constraint=models.UniqueConstraint(
                fields=("heat", "position"), name="one_heat_position"
            ),
        ),
        migrations.AddConstraint(
            model_name="result",
            constraint=models.CheckConstraint(
                check=models.Q(("position__gte", 1)),
                name="result_position_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="result",
            constraint=models.CheckConstraint(
                check=models.Q(("duration__gt", datetime.timedelta(0))),
                name="result_duration_positive",
            ),
        ),
    ]
