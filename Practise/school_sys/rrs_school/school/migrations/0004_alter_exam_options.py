from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("school", "0003_enrollment_model_test_id")]
    operations = [
        migrations.AlterModelOptions(
            name="exam",
            options={"ordering": ["-id", "-session__name"]},
        ),
    ]
