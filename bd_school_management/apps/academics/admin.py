from django.contrib import admin
from .models import AcademicClass, Section, Subject


@admin.register(AcademicClass)
class AcademicClassAdmin(admin.ModelAdmin):
    list_display = ("name", "numeric_value")


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("name", "academic_class")
    list_filter = ("academic_class",)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "total_marks", "has_practical", "is_optional")
    search_fields = ("name", "code")
    list_filter = ("has_practical", "is_optional")
