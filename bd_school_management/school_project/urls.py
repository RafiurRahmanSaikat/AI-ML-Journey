from django.contrib import admin
from django.urls import path
from apps.config.views import admin_dashboard, student_list_view, fee_list_view
from apps.students.views import student_portal_dashboard, add_student_view
from apps.cards.views import download_admit_card

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", admin_dashboard, name="admin_dashboard"),
    path("students/", student_list_view, name="student_list"),
    path("students/add/", add_student_view, name="add_student"),
    path("fees/", fee_list_view, name="fee_list"),
    path("portal/", student_portal_dashboard, name="student_portal"),
    path(
        "students/<int:student_id>/admit-card/<str:exam_name>/",
        download_admit_card,
        name="download_admit_card",
    ),
]
