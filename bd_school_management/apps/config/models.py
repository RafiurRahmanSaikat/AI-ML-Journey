# apps/config/models.py
from django.db import models


class SchoolConfig(models.Model):
    school_name = models.CharField(
        max_length=255, default="Bangladesh Model High School"
    )
    ein_number = models.CharField(
        max_length=50, unique=True, help_text="Educational Institution Number (EIN)"
    )
    est_year = models.PositiveIntegerField(help_text="Establishment Year, e.g., 1995")
    location = models.TextField(help_text="Full address/location")
    phone = models.CharField(max_length=20)
    email = models.EmailField()
    logo = models.ImageField(upload_to="school_logo/", blank=True, null=True)

    total_students = models.PositiveIntegerField(default=0)
    total_staff = models.PositiveIntegerField(default=0)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.school_name

    def save(self, *args, **kwargs):
        # Enforce singleton pattern (only 1 school config instance allowed)
        if not self.pk and SchoolConfig.objects.exists():
            raise ValueError(
                "Only one SchoolConfig instance is allowed. Edit the existing record."
            )
        super().save(*args, **kwargs)
