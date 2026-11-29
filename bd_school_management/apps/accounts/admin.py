from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, StudentProfile


class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Role & Contact", {"fields": ("role", "phone_number")}),
    )
    list_display = ("username", "email", "first_name", "last_name", "role", "is_staff")
    list_filter = ("role", "is_staff", "is_active")


admin.site.register(User, CustomUserAdmin)


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "birth_certificate_no",
        "father_name",
        "blood_group",
        "is_sponsored",
    )
    search_fields = ("full_name", "birth_certificate_no", "father_phone")
    list_filter = ("blood_group", "is_sponsored")
