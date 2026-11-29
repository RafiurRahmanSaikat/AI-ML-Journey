from django.shortcuts import render
from apps.accounts.models import StudentProfile, User
from apps.finance.models import FeeCollection


def admin_dashboard(trequest):
    total_students = StudentProfile.objects.count()
    total_staff = User.objects.filter(role="teacher").count()
    total_fees = FeeCollection.objects.count()

    context = {
        "total_students": total_students,
        "total_staff": total_staff,
        "total_fees": total_fees,
    }
    return render(trequest, "dashboard/home.html", context)


def student_list_view(request):
    students = StudentProfile.objects.all()
    return render(request, "dashboard/student_list.html", {"students": students})


def fee_list_view(request):
    fees = FeeCollection.objects.all().order_by("-payment_date")
    return render(request, "dashboard/fee_list.html", {"fees": fees})
