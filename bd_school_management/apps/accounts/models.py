from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ROLE_CHOICES = (
        ("admin", "Admin"),
        ("teacher", "Teacher"),
        ("student", "Student"),
        ("parent", "Parent"),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="student")
    phone_number = models.CharField(max_length=15, blank=True, null=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class StudentProfile(models.Model):
    BLOOD_GROUPS = [
        ("A+", "A+"),
        ("A-", "A-"),
        ("B+", "B+"),
        ("B-", "B-"),
        ("O+", "O+"),
        ("O-", "O-"),
        ("AB+", "AB+"),
        ("AB-", "AB-"),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="student_profile"
    )
    full_name = models.CharField(max_length=255)
    date_of_birth = models.DateField()
    birth_certificate_no = models.CharField(
        max_length=50, unique=True, help_text="17-digit Birth Registration Number"
    )
    blood_group = models.CharField(
        max_length=5, choices=BLOOD_GROUPS, blank=True, null=True
    )
    address = models.TextField()

    # Parents' Information
    father_name = models.CharField(max_length=255)
    father_phone = models.CharField(max_length=15)
    father_nid = models.CharField(
        max_length=50, blank=True, null=True, help_text="National ID Number"
    )

    mother_name = models.CharField(max_length=255)
    mother_phone = models.CharField(max_length=15)
    mother_nid = models.CharField(
        max_length=50, blank=True, null=True, help_text="National ID Number"
    )

    guardian_email = models.EmailField(blank=True, null=True)

    # Academic Tracking & Background
    is_sponsored = models.BooleanField(
        default=False, help_text="Sponsored student status"
    )
    previous_institute = models.CharField(max_length=255, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.full_name} - BC: {self.birth_certificate_no}"
