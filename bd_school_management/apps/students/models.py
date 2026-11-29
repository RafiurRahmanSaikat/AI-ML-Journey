from django.db import models
from apps.accounts.models import StudentProfile
from apps.academics.models import AcademicClass, Section


class StudentPromotion(models.Model):
    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="promotions"
    )
    from_class = models.ForeignKey(
        AcademicClass, on_delete=models.CASCADE, related_name="promoted_from"
    )
    to_class = models.ForeignKey(
        AcademicClass, on_delete=models.CASCADE, related_name="promoted_to"
    )
    academic_year = models.PositiveIntegerField(default=2026)
    is_promoted = models.BooleanField(default=True)
    remarks = models.TextField(blank=True, null=True)
    promoted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{student.full_name}: {self.from_class} -> {self.to_class} ({self.academic_year})"
