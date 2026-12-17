from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor


def copy_start_numbers(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    result = apps.get_model("races", "Result")
    registration = apps.get_model("races", "Registration")
    database = schema_editor.connection.alias
    numbers = registration.objects.filter(pk=models.OuterRef("registration_id"))
    result.objects.using(database).update(
        start_number=models.Subquery(numbers.values("race_number"))
    )


class Migration(migrations.Migration):
    dependencies = [("races", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="result",
            name="start_number",
            field=models.PositiveSmallIntegerField(
                "Номер на старте", editable=False, blank=True, null=True
            ),
        ),
        migrations.RunPython(copy_start_numbers, migrations.RunPython.noop),
    ]
