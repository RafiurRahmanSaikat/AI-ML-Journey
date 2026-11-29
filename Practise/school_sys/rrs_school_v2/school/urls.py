from django.contrib.auth import views as auth_views
from django.urls import path

from . import views_core as c, views_docs as d, views_exam as e, views_setup as s
from . import api

urlpatterns = [
    path("api/auth/csrf/", api.csrf, name="api_csrf"),
    path("api/auth/csrf", api.csrf),
    path("api/auth/login/", api.api_login, name="api_login"),
    path("api/auth/login", api.api_login),
    path("api/auth/logout/", api.api_logout, name="api_logout"),
    path("api/auth/logout", api.api_logout),
    path("api/me/", api.me, name="api_me"),
    path("api/me", api.me),
    path("api/dashboard/", api.dashboard, name="api_dashboard"),
    path("api/dashboard", api.dashboard),
    path("api/students/", api.students, name="api_students"),
    path("api/students", api.students),
    path("api/exams/", api.exams, name="api_exams"),
    path("api/exams", api.exams),
    path("login/", c.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", c.dashboard, name="dashboard"),
    path("session/switch/", c.switch_session, name="switch_session"),

    path("students/", c.student_list, name="student_list"),
    path("students/add/", c.student_form, name="student_add"),
    path("students/import/", c.student_import, name="student_import"),
    path("students/export/", c.student_export, name="student_export"),
    path("students/promote/", c.promote, name="promote"),
    path("students/<int:pk>/", c.student_detail, name="student_detail"),
    path("students/<int:pk>/edit/", c.student_form, name="student_edit"),
    path("students/<int:pk>/delete/", c.student_delete, name="student_delete"),
    path("import-template/<str:kind>.<str:fmt>", c.import_template, name="import_template"),

    path("teachers/", c.teacher_list, name="teacher_list"),
    path("teachers/add/", c.teacher_form, name="teacher_add"),
    path("teachers/import/", c.teacher_import, name="teacher_import"),
    path("teachers/<int:pk>/edit/", c.teacher_form, name="teacher_edit"),
    path("teachers/<int:pk>/delete/", c.teacher_delete, name="teacher_delete"),

    path("setup/settings/", s.settings_page, name="settings"),
    path("setup/document-templates/", s.document_templates_page, name="document_templates"),
    path("setup/sessions/", s.sessions_page, name="sessions"),
    path("setup/classes/", s.classes_page, name="classes"),
    path("setup/subjects/", s.subjects_page, name="subjects"),
    path("setup/subjects/add/", s.subject_form, name="subject_add"),
    path("setup/subjects/<int:pk>/", s.subject_form, name="subject_edit"),
    path("setup/subjects/<int:pk>/delete/", s.subject_delete, name="subject_delete"),
    path("setup/curriculum/", s.curriculum_page, name="curriculum"),

    path("exams/", e.exam_list, name="exam_list"),
    path("exams/add/", e.exam_form, name="exam_add"),
    path("exams/standard/", e.exam_standard, name="exam_standard"),
    path("exams/<int:pk>/edit/", e.exam_form, name="exam_edit"),
    path("exams/<int:pk>/delete/", e.exam_delete, name="exam_delete"),
    path("exams/<int:pk>/publish/", e.exam_publish, name="exam_publish"),
    path("exams/<int:pk>/random-fill/", e.exam_random_fill, name="exam_random_fill"),
    path("exams/<int:pk>/clear-marks/", e.exam_clear_marks, name="exam_clear_marks"),

    path("marks/", e.marks_home, name="marks_home"),
    path("marks/<int:pk>/", e.marks_grid, name="marks_grid"),
    path("marks/<int:pk>/data/", e.marks_data, name="marks_data"),
    path("marks/<int:pk>/save/", e.marks_save, name="marks_save"),

    path("results/", e.results_home, name="results_home"),
    path("results/<int:pk>/", e.result_detail, name="result_detail"),
    path("results/<int:pk>/student/<int:student_pk>/", e.result_student, name="result_student"),
    path("results/<int:pk>/export/<str:fmt>/", e.result_export, name="result_export"),

    path("documents/", d.documents_home, name="documents"),
    path("documents/students.json", d.students_json, name="students_json"),
    path("documents/<str:kind>/", d.document_view, name="document"),
    path("documents/<str:kind>/export/<str:fmt>/", d.document_export, name="document_export"),
]
