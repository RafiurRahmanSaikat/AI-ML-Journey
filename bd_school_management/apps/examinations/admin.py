# apps/examinations/admin.py
from django.contrib import admin
from .models import Exam, StudentMark


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ("name", "academic_year", "is_active")


@admin.register(StudentMark)
class StudentMarkAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "exam",
        "subject",
        "total_obtained",
        "letter_grade",
        "grade_point",
        "is_passed",
    )
    list_filter = ("exam", "letter_grade", "is_passed")
    search_fields = ("student__full_name", "subject__name")
