from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import forms, models
from .permissions import manager_required
from .services import engine, importer
from .services.sessions import get_active_session


class LoginView(auth_views.LoginView):
    template_name = "school/login.html"
    redirect_authenticated_user = True


@login_required
@require_POST
def switch_session(request):
    sess = models.AcademicSession.objects.filter(pk=request.POST.get("session")).first()
    if sess:
        request.session["session_id"] = sess.pk
    return redirect(request.POST.get("next") or "dashboard")


@login_required
def dashboard(request):
    sess = get_active_session(request)
    enr = models.Enrollment.objects.filter(session=sess, is_active=True)
    per_class = []
    for c in models.SchoolClass.objects.filter(is_enabled=True):
        qs = enr.filter(school_class=c)
        per_class.append(
            {
                "cls": c,
                "count": qs.count(),
                "sections": c.sections.filter(is_enabled=True).count(),
            }
        )
    exams = []
    for ex in models.Exam.objects.filter(session=sess).select_related("school_class"):
        expected = engine.expected_mark_count(ex)
        entered = ex.marks.count()
        exams.append(
            {
                "exam": ex,
                "expected": expected,
                "entered": entered,
                "pct": round(entered / expected * 100) if expected else 0,
            }
        )
    return render(
        request,
        "school/dashboard.html",
        {
            "stats": {
                "students": enr.count(),
                "teachers": models.Teacher.objects.filter(
                    kind="teacher", is_active=True
                ).count(),
                "staff": models.Teacher.objects.exclude(kind="teacher")
                .filter(is_active=True)
                .count(),
                "exams": len(exams),
            },
            "per_class": per_class,
            "exams": exams,
            "unenrolled": models.Student.objects.filter(status="active")
            .exclude(enrollments__session=sess)
            .count(),
        },
    )


# ---------------------------------------------------------------- students
def _class_meta():
    return {
        "sections": {
            s.id: s.school_class_id
            for s in models.Section.objects.filter(is_enabled=True)
        },
        "groups": {
            c.id: [cg.group_id for cg in c.group_settings.filter(is_enabled=True)]
            for c in models.SchoolClass.objects.all()
        },
    }


@login_required
def student_list(request):
    sess = get_active_session(request)
    p = request.GET
    if p.get("show") == "unenrolled":
        qs = models.Student.objects.filter(status="active").exclude(
            enrollments__session=sess
        )
        if p.get("q"):
            qs = qs.filter(Q(name__icontains=p["q"]) | Q(student_id__icontains=p["q"]))
        page = Paginator(qs.order_by("name"), 50).get_page(p.get("page"))
        return render(
            request,
            "school/students/list.html",
            {
                "page": page,
                "unenrolled": True,
                "classes": models.SchoolClass.objects.all(),
            },
        )
    qs = models.Enrollment.objects.filter(session=sess, is_active=True).select_related(
        "student", "school_class", "section", "group"
    )
    for key in ("school_class", "section", "group"):
        if p.get(key):
            qs = qs.filter(**{f"{key}_id": p[key]})
    if p.get("gender"):
        qs = qs.filter(student__gender=p["gender"])
    if p.get("q"):
        q = p["q"]
        qs = qs.filter(
            Q(student__name__icontains=q)
            | Q(student__student_id__icontains=q)
            | Q(student__mobile__icontains=q)
            | Q(student__father_name__icontains=q)
        )
    page = Paginator(qs, 50).get_page(p.get("page"))
    return render(
        request,
        "school/students/list.html",
        {
            "page": page,
            "classes": models.SchoolClass.objects.all(),
            "sections": models.Section.objects.select_related("school_class"),
            "groups": models.Group.objects.all(),
            "class_group_ids": {c.id: list(c.group_settings.filter(is_enabled=True).values_list("group_id", flat=True))
                                for c in models.SchoolClass.objects.all()},
            "total": qs.count(),
            "qs_keep": "&".join(f"{k}={v}" for k, v in p.items() if k != "page" and v),
        },
    )


@manager_required
def student_form(request, pk=None):
    sess = get_active_session(request)
    student = get_object_or_404(models.Student, pk=pk) if pk else None
    enr = student.enrollments.filter(session=sess).first() if student else None
    sf = forms.StudentForm(
        request.POST or None, request.FILES or None, instance=student, prefix="s"
    )
    ef = forms.EnrollmentForm(request.POST or None, instance=enr, prefix="e")
    if request.method == "POST" and sf.is_valid() and ef.is_valid():
        student = sf.save()
        e = ef.save(commit=False)
        e.student, e.session = student, sess
        e.save()
        messages.success(
            request, f"Saved {student.name} ({student.student_id}) in session {sess}."
        )
        return redirect("student_detail", pk=student.pk)
    return render(
        request,
        "school/students/form.html",
        {"sf": sf, "ef": ef, "student": student, "meta": _class_meta()},
    )


@login_required
def student_detail(request, pk):
    student = get_object_or_404(models.Student, pk=pk)
    sess = get_active_session(request)
    enr = (
        student.enrollments.filter(session=sess)
        .select_related("school_class", "section", "group", "fourth_subject")
        .first()
    )
    exams = (
        models.Exam.objects.filter(session=sess, school_class=enr.school_class)
        if enr
        else []
    )
    return render(
        request,
        "school/students/detail.html",
        {
            "s": student,
            "enr": enr,
            "exams": exams,
            "history": student.enrollments.select_related(
                "session", "school_class", "section", "group"
            ).order_by("-session__name"),
        },
    )


@manager_required
@require_POST
def student_delete(request, pk):
    s = get_object_or_404(models.Student, pk=pk)
    name = s.name
    s.delete()
    messages.success(request, f"Deleted {name} and all of their enrollments / marks.")
    return redirect("student_list")


@manager_required
def student_import(request):
    sess = get_active_session(request)
    report = None
    if request.method == "POST" and request.FILES.get("file"):
        target = (
            models.AcademicSession.objects.filter(
                pk=request.POST.get("session")
            ).first()
            or sess
        )
        try:
            rows = importer.read_rows(request.FILES["file"])
            report = importer.import_students(
                rows, target, update_existing=bool(request.POST.get("update"))
            )
            messages.success(
                request,
                f"Import finished for session {target}: {report['created']} created, {report['updated']} updated, {len(report['errors'])} errors.",
            )
        except Exception as exc:
            messages.error(request, f"Could not read file: {exc}")
    return render(
        request,
        "school/import.html",
        {
            "kind": "students",
            "title": "Import students",
            "report": report,
            "columns": importer.STUDENT_COLUMNS,
            "session_choice": True,
        },
    )


@login_required
def import_template(request, kind, fmt):
    if kind not in ("students", "staff"):
        raise Http404
    return importer.template_response(kind, "xlsx" if fmt == "xlsx" else "csv")


@login_required
def student_export(request):
    import csv
    from django.http import HttpResponse

    sess = get_active_session(request)
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="students-{sess.name}.csv"'
    resp.write("\ufeff")
    w = csv.writer(resp)
    w.writerow(importer.STUDENT_COLUMNS)
    qs = models.Enrollment.objects.filter(session=sess, is_active=True).select_related(
        "student", "school_class", "section", "group", "fourth_subject"
    )
    for e in qs:
        s = e.student
        w.writerow(
            [
                s.student_id,
                s.name,
                s.name_bn,
                s.gender,
                s.dob or "",
                s.blood_group,
                s.birth_certificate_no,
                s.religion,
                e.school_class.name,
                e.section.name if e.section else "",
                e.group.name if e.group else "",
                e.roll or "",
                e.fourth_subject.code if e.fourth_subject else "",
                s.father_name,
                s.father_name_bn,
                s.father_phone,
                s.mother_name,
                s.mother_name_bn,
                s.mother_phone,
                s.guardian_name,
                s.guardian_relation,
                s.mobile,
                s.address,
                s.permanent_address,
                s.previous_school,
                s.sponsor,
                s.admission_date or "",
                s.registration_no,
            ]
        )
    return resp


@manager_required
def promote(request):
    """Move students into the next session (and class) - pass-filtered when an annual exam exists."""
    sess = get_active_session(request)
    target = models.AcademicSession.objects.filter(
        pk=request.POST.get("target") or request.GET.get("target")
    ).first()
    cls_id = request.POST.get("school_class") or request.GET.get("school_class")
    cls = models.SchoolClass.objects.filter(pk=cls_id).first()
    rows = []
    if cls:
        exam = models.Exam.objects.filter(
            session=sess, school_class=cls, exam_type="annual"
        ).first()
        results = (
            {r["student_pk"]: r for r in engine.compute_exam_results(exam)}
            if exam
            else {}
        )
        for e in models.Enrollment.objects.filter(
            session=sess, school_class=cls, is_active=True
        ).select_related("student", "section", "group"):
            r = results.get(e.student_id)
            rows.append(
                {
                    "e": e,
                    "status": r["status"] if r else "-",
                    "gpa": r["gpa"] if r else None,
                    "auto": (r is None) or r["status"] == "Passed",
                }
            )
    if request.method == "POST" and request.POST.get("do") and target and cls:
        ids = set(int(i) for i in request.POST.getlist("promote"))
        next_cls = models.SchoolClass.objects.filter(level=cls.level + 1, is_enabled=True).first()
        moved = grad = 0
        for item in rows:
            e = item["e"]
            if e.id not in ids:
                continue
            if next_cls:
                sec = (
                    next_cls.sections.filter(name=e.section.name).first()
                    if e.section
                    else None
                )
                models.Enrollment.objects.update_or_create(
                    student=e.student,
                    session=target,
                    defaults={
                        "school_class": next_cls,
                        "section": sec or next_cls.sections.first(),
                        "roll": None,
                        "group": (
                            e.group
                            if next_cls.group_settings.filter(group=e.group).exists()
                            else None
                        ),
                        "fourth_subject": e.fourth_subject if next_cls.level in range(8, 11) else None,
                        "is_active": True,
                    },
                )
                moved += 1
            else:
                e.student.status = "passed_out"
                e.student.save(update_fields=["status"])
                grad += 1
            e.is_active = False
            e.save(update_fields=["is_active"])
        messages.success(
            request,
            f"Promoted {moved} students to session {target}; {grad} marked passed-out.",
        )
        return redirect(f"{request.path}?school_class={cls.id}&target={target.id}")
    return render(
        request,
        "school/students/promote.html",
        {
            "classes": models.SchoolClass.objects.all(),
            "cls": cls,
            "target": target,
            "rows": rows,
            "sessions": models.AcademicSession.objects.exclude(pk=sess.pk),
        },
    )


# ---------------------------------------------------------------- teachers & staff
@login_required
def teacher_list(request):
    qs = models.Teacher.objects.all()
    kind = request.GET.get("kind")
    if kind:
        qs = qs.filter(kind=kind)
    if request.GET.get("q"):
        qs = qs.filter(
            Q(name__icontains=request.GET["q"])
            | Q(designation__icontains=request.GET["q"])
        )
    return render(
        request,
        "school/teachers/list.html",
        {"teachers": qs.select_related("user"), "kind": kind},
    )


@manager_required
def teacher_form(request, pk=None):
    t = get_object_or_404(models.Teacher, pk=pk) if pk else None
    form = forms.TeacherForm(request.POST or None, request.FILES or None, instance=t)
    if request.method == "POST" and form.is_valid():
        t = form.save()
        if form.cleaned_data.get("create_login") and not t.user_id:
            u = importer.make_login(t)
            messages.info(request, f"Login created: {u.username} / password123")
        messages.success(request, f"Saved {t.name}.")
        return redirect("teacher_list")
    return render(
        request,
        "school/form.html",
        {
            "form": form,
            "title": f"{'Edit' if t else 'Add'} teacher / staff",
            "back": "teacher_list",
        },
    )


@manager_required
@require_POST
def teacher_delete(request, pk):
    t = get_object_or_404(models.Teacher, pk=pk)
    if t.user_id:
        t.user.delete()
    t.delete()
    messages.success(request, "Deleted.")
    return redirect("teacher_list")


@manager_required
def teacher_import(request):
    report = None
    if request.method == "POST" and request.FILES.get("file"):
        try:
            rows = importer.read_rows(request.FILES["file"])
            report = importer.import_staff(
                rows, create_logins=bool(request.POST.get("logins"))
            )
            messages.success(
                request,
                f"{report['created']} created, {report['updated']} updated, {len(report['errors'])} errors.",
            )
        except Exception as exc:
            messages.error(request, f"Could not read file: {exc}")
    return render(
        request,
        "school/import.html",
        {
            "kind": "staff",
            "title": "Import teachers & staff",
            "report": report,
            "columns": importer.STAFF_COLUMNS,
            "logins": True,
        },
    )
