from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("school", "0002_school_config_document_template")]
    operations = [
        migrations.AddField(
            model_name="enrollment",
            name="model_test_id",
            field=models.CharField(
                blank=True, help_text="Generated seat-planning ID", max_length=40
            ),
        ),
    ]
