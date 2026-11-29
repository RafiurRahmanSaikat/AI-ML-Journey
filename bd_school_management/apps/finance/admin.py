# apps/finance/admin.py
from django.contrib import admin
from .models import FeeCollection


@admin.register(FeeCollection)
class FeeCollectionAdmin(admin.ModelAdmin):
    list_display = (
        "memo_number",
        "student",
        "fee_type",
        "amount",
        "month_for",
        "payment_date",
        "collected_by",
    )
    search_fields = (
        "memo_number",
        "student__full_name",
        "student__birth_certificate_no",
    )
    list_filter = ("fee_type", "payment_date")
