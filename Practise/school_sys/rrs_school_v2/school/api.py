from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.http import require_GET, require_POST
import json

from . import models
from .services import engine
from .services.sessions import get_active_session


def _user_payload(user):
    return {
        "id": user.pk,
        "username": user.username,
        "name": user.get_full_name() or user.username,
        "role": user.role,
        "is_manager": user.is_manager,
        "can_enter_marks": user.can_enter_marks,
    }


@require_GET
def csrf(request):
    return JsonResponse({"csrfToken": get_token(request)})


@require_POST
def api_login(request):
    username = request.POST.get("username") or request.POST.get("username_json")
    password = request.POST.get("password") or request.POST.get("password_json")
    if not username or not password:
        try:
            body = json.loads(request.body or "{}")
        except (TypeError, ValueError):
            body = {}
        username = username or body.get("username")
        password = password or body.get("password")
    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse({"detail": "Invalid username or password."}, status=401)
    login(request, user)
    return JsonResponse({"user": _user_payload(user)})


@require_POST
def api_logout(request):
    logout(request)
    return JsonResponse({"ok": True})


@login_required
@require_GET
def me(request):
    session = get_active_session(request)
    school = models.SchoolConfig.get()
    return JsonResponse({
        "user": _user_payload(request.user),
        "school": {
            "name": school.name,
            "eiin": school.ein,
            "established": school.estd,
            "location": school.location,
            "address": school.address,
            "phone": school.phone,
            "email": school.email,
            "motto": school.school_motto,
            "logo": request.build_absolute_uri(school.logo.url) if school.logo else None,
        },
        "active_session": {"id": session.pk, "name": session.name} if session else None,
        "sessions": list(models.AcademicSession.objects.values("id", "name", "is_current")),
    })


@login_required
@require_GET
def dashboard(request):
    session = get_active_session(request)
    enrollments = models.Enrollment.objects.filter(session=session, is_active=True)
    exams = models.Exam.objects.filter(session=session).select_related("school_class")
    exam_rows = []
    for exam in exams:
        expected = engine.expected_mark_count(exam)
        entered = exam.marks.count()
        exam_rows.append({
            "id": exam.pk,
            "name": exam.name,
            "class_name": exam.school_class.name,
            "published": exam.is_published,
            "expected_marks": expected,
            "entered_marks": entered,
            "progress": round(entered / expected * 100) if expected else 0,
        })
    return JsonResponse({
        "stats": {
            "students": enrollments.count(),
            "teachers": models.Teacher.objects.filter(kind="teacher", is_active=True).count(),
            "staff": models.Teacher.objects.exclude(kind="teacher").filter(is_active=True).count(),
            "exams": len(exam_rows),
        },
        "exams": exam_rows,
        "classes": [
            {"id": school_class.pk, "name": school_class.name,
             "students": enrollments.filter(school_class=school_class).count(),
             "sections": school_class.sections.filter(is_enabled=True).count()}
            for school_class in models.SchoolClass.objects.filter(is_enabled=True)
        ],
    })


@login_required
@require_GET
def students(request):
    session = get_active_session(request)
    query = request.GET.get("q", "").strip()
    queryset = models.Enrollment.objects.filter(
        session=session, is_active=True
    ).select_related("student", "school_class", "section", "group").order_by(
        "school_class__level", "section__name", "roll", "student__name"
    )
    if query:
        queryset = queryset.filter(
            Q(student__name__icontains=query)
            | Q(student__student_id__icontains=query)
            | Q(student__mobile__icontains=query)
        )
    if request.GET.get("school_class"):
        queryset = queryset.filter(school_class_id=request.GET["school_class"])
    if request.GET.get("section"):
        queryset = queryset.filter(section_id=request.GET["section"])
    if request.GET.get("group"):
        queryset = queryset.filter(group_id=request.GET["group"])
    page = Paginator(queryset, min(int(request.GET.get("page_size", 25)), 100)).get_page(request.GET.get("page"))
    return JsonResponse({
        "count": page.paginator.count,
        "page": page.number,
        "pages": page.paginator.num_pages,
        "results": [{
            "id": enrollment.student_id,
            "enrollment_id": enrollment.pk,
            "student_id": enrollment.student.student_id,
            "name": enrollment.student.name,
            "roll": enrollment.roll,
            "class_name": enrollment.school_class.name,
            "section": enrollment.section.name if enrollment.section else "",
            "group": enrollment.group.name if enrollment.group else "",
            "status": enrollment.student.status,
        } for enrollment in page.object_list],
    })


@login_required
@require_GET
def exams(request):
    session = get_active_session(request)
    queryset = models.Exam.objects.filter(session=session).select_related("school_class")
    return JsonResponse({"results": [{
        "id": exam.pk,
        "name": exam.name,
        "type": exam.get_exam_type_display(),
        "class_name": exam.school_class.name,
        "session": exam.session.name,
        "start_date": exam.start_date,
        "end_date": exam.end_date,
        "published": exam.is_published,
    } for exam in queryset]})
