from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..context_processors import get_view_session
from ..decorators import admin_required
from ..forms import EnrollmentForm, StaffForm, StudentForm, UploadForm
from ..models import Enrollment, Exam, Group, SchoolClass, Section, Staff, Student, Subject, User
from ..services import exports, imports


def _filtered_enrollments(request, session):
    qs = (Enrollment.objects.filter(session=session).select_related("student", "school_class", "section", "group")
          .order_by("school_class__level", "section__name", "roll", "student__name"))
    g = request.GET
    if g.get("class"):
        qs = qs.filter(school_class_id=g["class"])
    if g.get("section"):
        qs = qs.filter(section_id=g["section"])
    if g.get("group") == "none":
        qs = qs.filter(group__isnull=True, school_class__has_groups=True)
    elif g.get("group"):
        qs = qs.filter(group_id=g["group"])
    if g.get("status"):
        qs = qs.filter(student__status=g["status"])
    else:
        qs = qs.filter(is_active=True)
    q = (g.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(student__name__icontains=q) | Q(student__student_id__icontains=q) |
                       Q(student__father_name__icontains=q) | Q(student__phone__icontains=q) |
                       Q(student__registration_no__icontains=q) | Q(roll__iexact=q if q.isdigit() else -1))
    return qs


@login_required
def student_list(request):
    session = get_view_session(request)
    qs = _filtered_enrollments(request, session)
    if request.GET.get("export") in ("csv", "xlsx"):
        return exports.tabular_response(exports.STUDENT_TEMPLATE_COLS, exports.students_rows(qs),
                                        request.GET["export"], f"students-{session.name}")
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    classes = SchoolClass.objects.filter(is_enabled=True)
    sections = Section.objects.filter(school_class_id=request.GET["class"]) if request.GET.get("class") else Section.objects.select_related("school_class")
    return render(request, "school/students/list.html", {
        "page_obj": page, "classes": classes, "sections": sections, "groups": Group.objects.all(),
        "total": qs.count(), "page": "students", "f": request.GET})


@admin_required
@require_POST
def student_bulk(request):
    session = get_view_session(request)
    ids = request.POST.getlist("ids")
    action = request.POST.get("action")
    qs = Enrollment.objects.filter(session=session, pk__in=ids)
    n = qs.count()
    if not n:
        messages.error(request, "Select at least one student.")
    elif action == "set_group":
        g = Group.objects.filter(pk=request.POST.get("group")).first()
        qs.filter(school_class__has_groups=True).update(group=g)
        messages.success(request, f"Group set to {g or 'none'} for students in classes that have groups.")
    elif action == "set_section":
        sec = Section.objects.filter(pk=request.POST.get("section")).first()
        updated = qs.filter(school_class=sec.school_class).update(section=sec) if sec else qs.update(section=None)
        messages.success(request, f"{updated} student(s) moved to section {sec.name if sec else 'none'} (only students of the same class are moved).")
    elif action == "deactivate":
        qs.update(is_active=False)
        messages.success(request, f"{n} student(s) removed from this session's list.")
    return redirect(request.POST.get("next") or "students")


def _enrollment_for(student, session):
    return Enrollment.objects.filter(student=student, session=session).first() if student else None


@admin_required
def student_edit(request, pk=None):
    session = get_view_session(request)
    student = get_object_or_404(Student, pk=pk) if pk else None
    enr = _enrollment_for(student, session)
    form = StudentForm(request.POST or None, request.FILES or None, instance=student)
    eform = EnrollmentForm(request.POST or None, instance=enr, prefix="enr")
    if request.method == "POST" and form.is_valid() and eform.is_valid():
        s = form.save()
        e = eform.save(commit=False)
        e.student, e.session = s, session
        e.save()
        messages.success(request, f"{s.name} saved.")
        return redirect("student_detail", pk=s.pk)
    return render(request, "school/students/form.html", {
        "form": form, "eform": eform, "student": student, "page": "students",
        "sections": Section.objects.select_related("school_class"),
        "class_groups": {c.id: c.has_groups for c in SchoolClass.objects.all()}})


@login_required
def student_detail(request, pk):
    student = get_object_or_404(Student, pk=pk)
    session = get_view_session(request)
    history = student.enrollments.select_related("session", "school_class", "section", "group").order_by("-session__name")
    current = next((h for h in history if h.session_id == session.id), None)
    exams = Exam.objects.filter(session=session, school_class=current.school_class) if current else []
    return render(request, "school/students/detail.html", {"s": student, "history": history, "current": current,
                                                           "exams": exams, "page": "students"})


@admin_required
@require_POST
def student_delete(request, pk):
    s = get_object_or_404(Student, pk=pk)
    name = s.name
    s.delete()
    messages.success(request, f"{name} deleted (with all marks).")
    return redirect("students")


@admin_required
def student_import(request):
    session = get_view_session(request)
    report = None
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            rows = imports.read_rows(request.FILES["file"])
            default_group = Group.objects.filter(pk=request.POST.get("default_group")).first()
            report = imports.import_students(rows, session=session, default_group=default_group,
                                             default_section=request.POST.get("default_section", "").strip().upper())
            ok = report["created"] + report["updated"]
            (messages.success if ok else messages.warning)(
                request, f"Imported into session {session}: {report['created']} new, {report['updated']} updated.")
        except Exception as exc:
            messages.error(request, f"Could not read the file: {exc}")
    return render(request, "school/students/import.html", {"form": form, "report": report, "groups": Group.objects.all(),
                                                            "page": "students"})


@login_required
def student_template(request):
    fmt = request.GET.get("fmt", "csv")
    sample = [["", 1, "RAHIM UDDIN", "", "M", "2012-05-14", "Islam", "B+", "20121234567890123", "Seven", "A", "",
               "", "ABDUL KARIM", "", "01712345678", "Farmer", "RAHELA BEGUM", "", "", "Housewife", "", "", "",
               "Sultanpur", "", "2023-01-05", "Sultanpur Primary School", "Six", "", ""]]
    return exports.tabular_response(exports.STUDENT_TEMPLATE_COLS, sample, fmt, "student-import-template")


# ------------------------------------------------------------------ staff
@login_required
def staff_list(request):
    qs = Staff.objects.all()
    if request.GET.get("kind"):
        qs = qs.filter(kind=request.GET["kind"])
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(designation__icontains=q) | Q(mobile__icontains=q))
    if request.GET.get("export") in ("csv", "xlsx"):
        return exports.tabular_response(exports.STAFF_TEMPLATE_COLS, exports.staff_rows(qs), request.GET["export"], "staff")
    return render(request, "school/staff/list.html", {"staff": qs.select_related("user"), "kinds": Staff.Kind.choices,
                                                      "f": request.GET, "page": "staff"})


@admin_required
def staff_edit(request, pk=None):
    obj = get_object_or_404(Staff, pk=pk) if pk else None
    form = StaffForm(request.POST or None, request.FILES or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        s = form.save()
        if request.POST.get("create_login") and not s.user_id:
            role = {"head": "headmaster", "office": "staff"}.get(s.kind, "teacher")
            u = User.objects.create_user(username=imports._unique_username(s.name.split()[-1]),
                                         password=imports.DEFAULT_PASSWORD, first_name=s.name[:150], role=role)
            s.user = u
            s.save(update_fields=["user"])
            messages.info(request, f"Login created: {u.username} / {imports.DEFAULT_PASSWORD}")
        messages.success(request, f"{s.name} saved.")
        return redirect("staff")
    return render(request, "school/staff/form.html", {"form": form, "obj": obj, "page": "staff"})


@admin_required
@require_POST
def staff_delete(request, pk):
    s = get_object_or_404(Staff, pk=pk)
    if s.user_id:
        s.user.delete()
    s.delete()
    messages.success(request, "Staff member deleted.")
    return redirect("staff")


@admin_required
def staff_import(request):
    report = None
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            report = imports.import_staff(imports.read_rows(request.FILES["file"]),
                                          create_users=request.POST.get("create_users") == "1")
            messages.success(request, f"Staff import: {report['created']} new, {report['updated']} updated.")
        except Exception as exc:
            messages.error(request, f"Could not read the file: {exc}")
    return render(request, "school/staff/import.html", {"form": form, "report": report, "page": "staff"})


@login_required
def staff_template(request):
    sample = [["Mitun Debnath", "", "Assistant Teacher", "Teacher", "Math", "", "M", "", "", "", "01700000000", "", "Thanagaon", "2022-01-10", "B.Sc"]]
    return exports.tabular_response(exports.STAFF_TEMPLATE_COLS, sample, request.GET.get("fmt", "csv"), "staff-import-template")
