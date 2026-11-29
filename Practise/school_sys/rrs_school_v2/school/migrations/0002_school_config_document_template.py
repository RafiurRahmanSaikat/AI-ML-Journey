from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("school", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="schoolconfig",
            name="class_teacher_signature_label",
            field=models.CharField(default="Class teacher", max_length=80),
        ),
        migrations.AddField(
            model_name="schoolconfig",
            name="guardian_signature_label",
            field=models.CharField(default="Guardian", max_length=80),
        ),
        migrations.AddField(
            model_name="schoolconfig",
            name="headmaster_signature",
            field=models.ImageField(blank=True, null=True, upload_to="signatures/"),
        ),
        migrations.AddField(
            model_name="schoolconfig",
            name="model_test_id_prefix_boy",
            field=models.CharField(default="0", max_length=10),
        ),
        migrations.AddField(
            model_name="schoolconfig",
            name="model_test_id_prefix_girl",
            field=models.CharField(default="1", max_length=10),
        ),
        migrations.AddField(
            model_name="schoolconfig",
            name="model_test_id_suffix_commerce",
            field=models.CharField(default="3", max_length=10),
        ),
        migrations.AddField(
            model_name="schoolconfig",
            name="model_test_id_suffix_science",
            field=models.CharField(default="2", max_length=10),
        ),
        migrations.AddField(
            model_name="schoolconfig",
            name="school_motto",
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.CreateModel(
            name="DocumentTemplate",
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
                ("kind", models.CharField(max_length=40)),
                ("name", models.CharField(max_length=100)),
                ("page_size", models.CharField(default="A4", max_length=20)),
                ("margin_mm", models.PositiveSmallIntegerField(default=14)),
                ("show_header", models.BooleanField(default=True)),
                ("show_footer", models.BooleanField(default=True)),
                ("show_guardian_signature", models.BooleanField(default=True)),
                ("show_class_teacher_signature", models.BooleanField(default=True)),
                ("show_headmaster_signature", models.BooleanField(default=True)),
                ("custom_text", models.TextField(blank=True)),
                ("is_default", models.BooleanField(default=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["-is_default", "-updated_at"],
                "unique_together": {("kind", "name")},
            },
        ),
    ]
