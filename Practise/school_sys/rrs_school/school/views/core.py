from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..context_processors import SESSION_KEY, get_view_session
from ..decorators import admin_required
from ..forms import ConfigForm, SessionForm
from ..models import (AcademicSession, Enrollment, Exam, SchoolClass, SchoolConfig, Section, Staff)
from ..services import bootstrap
from ..services.result_engine import expected_mark_count


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    error = ""
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("username", "").strip(),
                            password=request.POST.get("password", ""))
        if user:
            login(request, user)
            return redirect(request.GET.get("next") or "dashboard")
        error = "Wrong username or password."
    return render(request, "school/login.html", {"error": error})


def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def dashboard(request):
    session = get_view_session(request)
    enrollments = Enrollment.objects.filter(session=session, is_active=True)
    by_class = []
    for cls in SchoolClass.objects.filter(is_enabled=True):
        qs = enrollments.filter(school_class=cls)
        secs = list(Section.objects.filter(school_class=cls, is_active=True))
        per_sec = {s.id: qs.filter(section=s).count() for s in secs}
        by_class.append({"cls": cls, "total": qs.count(),
                         "sections": [(s, per_sec[s.id]) for s in secs],
                         "unassigned": qs.filter(section__isnull=True).count(),
                         "male": qs.filter(student__gender="M").count(), "female": qs.filter(student__gender="F").count()})
    exams = []
    for exam in Exam.objects.filter(session=session).select_related("school_class", "session"):
        entered, expected = expected_mark_count(exam)
        exams.append({"exam": exam, "entered": entered, "expected": expected,
                      "pct": round(entered / expected * 100) if expected else 0})
    return render(request, "school/dashboard.html", {
        "total_students": enrollments.count(), "staff_count": Staff.objects.filter(is_active=True).count(),
        "exam_count": len(exams), "by_class": by_class, "exams": exams,
        "no_students": not enrollments.exists(), "page": "dashboard"})


@login_required
@require_POST
def switch_session(request):
    sid = request.POST.get("session")
    s = AcademicSession.objects.filter(pk=sid).first()
    if s:
        if s.is_current:
            request.session.pop(SESSION_KEY, None)
        else:
            request.session[SESSION_KEY] = s.id
    return redirect(request.POST.get("next") or request.META.get("HTTP_REFERER") or "dashboard")


@login_required
def back_to_current(request):
    request.session.pop(SESSION_KEY, None)
    return redirect(request.GET.get("next") or "dashboard")


# ------------------------------------------------------------------ settings
@admin_required
def settings_view(request):
    cfg = SchoolConfig.get()
    if request.method == "POST":
        form = ConfigForm(request.POST, request.FILES, instance=cfg)
        scale, bad = [], False
        for mn, mx, g, p in zip(request.POST.getlist("gs_min"), request.POST.getlist("gs_max"),
                                request.POST.getlist("gs_grade"), request.POST.getlist("gs_gp")):
            if not g.strip():
                continue
            try:
                scale.append({"min": int(mn), "max": int(mx), "grade": g.strip(), "gp": float(p)})
            except ValueError:
                bad = True
        if bad or not scale:
            messages.error(request, "Grading scale rows need numbers for min, max and GP.")
        elif form.is_valid():
            obj = form.save(commit=False)
            obj.grading_scale = sorted(scale, key=lambda r: -r["min"])
            obj.save()
            messages.success(request, "Settings saved.")
            return redirect("settings")
    else:
        form = ConfigForm(instance=cfg)
    return render(request, "school/settings.html", {"form": form, "cfg": cfg, "scale": cfg.grading_scale, "page": "settings"})


@admin_required
def reset_scale(request):
    from ..constants import GRADING_SCALE
    cfg = SchoolConfig.get()
    cfg.grading_scale = [dict(r) for r in GRADING_SCALE]
    cfg.pass_percent = 33
    cfg.require_component_pass = True
    cfg.fourth_subject_threshold = 2
    cfg.save()
    messages.success(request, "Pass mark and grading scale reset to the NCTB defaults.")
    return redirect("settings")


# ------------------------------------------------------------------ academic sessions
@admin_required
def sessions_view(request):
    sessions = []
    for s in AcademicSession.objects.all():
        sessions.append({"s": s, "students": Enrollment.objects.filter(session=s).count(),
                         "exams": Exam.objects.filter(session=s).count()})
    form = SessionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        bootstrap.ensure_standard_exams(obj)
        messages.success(request, f"Session {obj.name} created with the standard exams.")
        return redirect("sessions")
    return render(request, "school/sessions.html", {"sessions": sessions, "form": form, "page": "sessions"})


@admin_required
@require_POST
def session_set_current(request, pk):
    s = get_object_or_404(AcademicSession, pk=pk)
    s.is_current = True
    s.save()
    request.session.pop(SESSION_KEY, None)
    messages.success(request, f"{s.name} is now the current academic session.")
    return redirect("sessions")


@admin_required
def session_promote(request, pk):
    """Copy students of the previous session into this session, one class up (class Ten -> passed out)."""
    target = get_object_or_404(AcademicSession, pk=pk)
    source = target.previous
    if not source:
        messages.error(request, "There is no earlier session to promote from.")
        return redirect("sessions")
    classes = {c.level: c for c in SchoolClass.objects.all()}
    src = Enrollment.objects.filter(session=source, is_active=True).select_related("student", "school_class", "section", "group")
    if request.method == "POST":
        keep_roll = request.POST.get("keep_roll") == "1"
        only_passed = request.POST.get("only_passed") == "1"
        done = skipped = graduated = 0
        passed_ids = None
        if only_passed:
            from ..services.result_engine import compute_exam_results
            passed_ids = set()
            for cls in classes.values():
                ex = (Exam.objects.filter(session=source, school_class=cls, exam_type__in=["annual", "test"])
                      .order_by("-exam_type").first())
                if ex:
                    res, _ = compute_exam_results(ex)
                    passed_ids |= {r["enrollment"].id for r in res if r["status"] == "Passed"}
        for e in src:
            if passed_ids is not None and e.id not in passed_ids:
                skipped += 1
                continue
            nxt = classes.get(e.school_class.level + 1)
            if not nxt:
                e.student.status = "passed_out"
                e.student.save(update_fields=["status"])
                graduated += 1
                continue
            sec = Section.objects.filter(school_class=nxt, name=e.section.name).first() if e.section else None
            if e.section and not sec:
                sec = Section.objects.create(school_class=nxt, name=e.section.name)
            group = e.group if nxt.has_groups else None
            _, made = Enrollment.objects.get_or_create(
                student=e.student, session=target,
                defaults={"school_class": nxt, "section": sec, "group": group,
                          "roll": e.roll if keep_roll else None, "fourth_subject": e.fourth_subject})
            done += int(made)
        messages.success(request, f"Promoted {done} students to {target.name}; {graduated} passed out; {skipped} not promoted.")
        return redirect("sessions")
    return render(request, "school/promote.html", {"target": target, "source": source, "count": src.count(), "page": "sessions"})
