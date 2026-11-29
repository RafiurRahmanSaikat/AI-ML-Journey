from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django import forms
from apps.accounts.models import User, StudentProfile
from apps.examinations.models import StudentMark
from apps.attendance.models import DailyAttendance
from apps.finance.models import FeeCollection


class StudentRegistrationForm(forms.ModelForm):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none",
                "placeholder": "e.g. student_rahim",
            }
        ),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={
                "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none",
                "placeholder": "••••••••",
            }
        )
    )

    class Meta:
        model = StudentProfile
        fields = [
            "full_name",
            "date_of_birth",
            "birth_certificate_no",
            "blood_group",
            "address",
            "father_name",
            "father_phone",
            "father_nid",
            "mother_name",
            "mother_phone",
            "mother_nid",
            "guardian_email",
            "is_sponsored",
            "previous_institute",
        ]
        widgets = {
            "full_name": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "date_of_birth": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none",
                }
            ),
            "birth_certificate_no": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "blood_group": forms.Select(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "address": forms.Textarea(
                attrs={
                    "rows": 2,
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none",
                }
            ),
            "father_name": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "father_phone": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "father_nid": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "mother_name": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "mother_phone": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "mother_nid": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "guardian_email": forms.EmailInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
            "is_sponsored": forms.CheckboxInput(
                attrs={
                    "class": "h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded"
                }
            ),
            "previous_institute": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
                }
            ),
        }

    def save(self, commit=True):
        user = User.objects.create_user(
            username=self.cleaned_data["username"],
            password=self.cleaned_data["password"],
            role="student",
        )
        student = super().save(commit=False)
        student.user = user
        if commit:
            student.save()
        return student


@login_required
def student_portal_dashboard(request):
    try:
        student = request.user.student_profile
    except StudentProfile.DoesNotExist:
        student = StudentProfile.objects.first()

    if not student:
        return render(
            request,
            "dashboard/student_portal.html",
            {"error": "No student profile found."},
        )

    marks = StudentMark.objects.filter(student=student)
    attendance_records = DailyAttendance.objects.filter(student=student).order_by(
        "-date"
    )[:30]
    fees = FeeCollection.objects.filter(student=student).order_by("-payment_date")

    total_present = DailyAttendance.objects.filter(
        student=student, status="Present"
    ).count()
    total_absent = DailyAttendance.objects.filter(
        student=student, status="Absent"
    ).count()

    context = {
        "student": student,
        "marks": marks,
        "attendance_records": attendance_records,
        "fees": fees,
        "total_present": total_present,
        "total_absent": total_absent,
    }
    return render(request, "dashboard/student_portal.html", context)


def add_student_view(request):
    if request.method == "POST":
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("student_list")
    else:
        form = StudentRegistrationForm()
    return render(request, "dashboard/add_student.html", {"form": form})
