# apps/config/admin.py
from django.contrib import admin
from .models import SchoolConfig


@admin.register(SchoolConfig)
class SchoolConfigAdmin(admin.ModelAdmin):
    list_display = ("school_name", "ein_number", "est_year", "phone", "email")
