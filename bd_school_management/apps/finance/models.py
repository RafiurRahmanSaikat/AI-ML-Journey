from django.db import models
from apps.accounts.models import StudentProfile


class FeeCollection(models.Model):
    FEE_TYPES = [
        ("Tuition Fee", "Tuition Fee"),
        ("Admission Fee", "Admission Fee"),
        ("Exam Fee", "Exam Fee"),
        ("Lab Fee", "Lab Fee"),
        ("Session Charge", "Session Charge"),
    ]
    memo_number = models.CharField(
        max_length=50, unique=True, help_text="Cash Receipt Memo Number"
    )
    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="fees"
    )
    fee_type = models.CharField(max_length=50, choices=FEE_TYPES)
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    month_for = models.CharField(
        max_length=20, blank=True, null=True, help_text="e.g., January 2026"
    )
    payment_date = models.DateField(auto_now_add=True)
    collected_by = models.CharField(max_length=100, help_text="Staff/Cashier Name")
    remarks = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"Memo: {self.memo_number} | {self.student.full_name} - ৳{self.amount}"
