from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("races", "0002_result_start_number")]

    operations = [
        migrations.AlterField(
            model_name="result",
            name="start_number",
            field=models.PositiveSmallIntegerField(
                "Номер на старте", editable=False, blank=True
            ),
        ),
        migrations.AddConstraint(
            model_name="result",
            constraint=models.UniqueConstraint(
                fields=["heat", "start_number"], name="one_start_number_per_heat"
            ),
        ),
    ]
