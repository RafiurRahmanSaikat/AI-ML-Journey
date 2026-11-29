from django.db import models
from apps.accounts.models import StudentProfile
from apps.academics.models import AcademicClass, Section


class DailyAttendance(models.Model):
    STATUS_CHOICES = [
        ("Present", "Present"),
        ("Absent", "Absent"),
        ("Late", "Late"),
    ]
    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="attendances"
    )
    academic_class = models.ForeignKey(AcademicClass, on_delete=models.CASCADE)
    section = models.ForeignKey(Section, on_delete=models.CASCADE)
    date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="Present")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "date")

    def __str__(self):
        return f"{self.student.full_name} - {self.date} ({self.status})"
