import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..constants import COMP_KEYS
from ..context_processors import get_view_session
from ..decorators import admin_required
from ..forms import ExamForm, UploadForm
from ..models import Enrollment, Exam, Group, Mark, SchoolClass, Section
from ..services import bootstrap, exports, imports
from ..services.marks import allowed_subjects, exam_enrollments, save_entries
from ..services.result_engine import (compute_exam_results, exam_settings, expected_mark_count, summarize)


# ------------------------------------------------------------------ exam list / CRUD
@login_required
def exam_list(request):
    session = get_view_session(request)
    rows = []
    for exam in Exam.objects.filter(session=session).select_related("school_class", "session"):
        entered, expected = expected_mark_count(exam)
        rows.append({"exam": exam, "entered": entered, "expected": expected,
                     "pct": round(entered / expected * 100) if expected else 0,
                     "students": Enrollment.objects.filter(session=session, school_class=exam.school_class, is_active=True).count()})
    by_class = {}
    for r in rows:
        by_class.setdefault(r["exam"].school_class, []).append(r)
    return render(request, "school/exams/list.html", {"by_class": by_class, "count": len(rows), "page": "exams"})


@admin_required
@require_POST
def exam_generate(request):
    session = get_view_session(request)
    n = bootstrap.ensure_standard_exams(session)
    messages.success(request, f"{n} standard exam(s) created for {session.name}." if n else "All standard exams already exist.")
    return redirect("exams")


@admin_required
def exam_edit(request, pk=None):
    exam = get_object_or_404(Exam, pk=pk) if pk else None
    session = get_view_session(request)
    form = ExamForm(request.POST or None, instance=exam, initial={"session": session} if not exam else None)
    if request.method == "POST" and form.is_valid():
        e = form.save()
        messages.success(request, f"{e.name} saved.")
        return redirect("exams")
    return render(request, "school/exams/form.html", {"form": form, "exam": exam, "page": "exams"})


@admin_required
@require_POST
def exam_delete(request, pk):
    e = get_object_or_404(Exam, pk=pk)
    n = e.marks.count()
    e.delete()
    messages.success(request, f"{e.name} deleted ({n} mark records removed).")
    return redirect("exams")


# ------------------------------------------------------------------ mark entry
def _exam(pk):
    return get_object_or_404(Exam.objects.select_related("school_class", "session"), pk=pk)


@login_required
def marks_entry(request, pk):
    exam = _exam(pk)
    sections = Section.objects.filter(school_class=exam.school_class)
    groups = Group.objects.filter(class_settings__school_class=exam.school_class, class_settings__is_enabled=True) \
        if exam.school_class.has_groups else Group.objects.none()
    return render(request, "school/exams/marks.html", {
        "exam": exam, "sections": sections, "groups": groups, "upload": UploadForm(),
        "locked": exam.is_published and not request.user.is_admin_role, "page": "exams"})


@login_required
def marks_data(request, pk):
    exam = _exam(pk)
    enrollments = exam_enrollments(exam)
    if request.GET.get("section"):
        enrollments = [e for e in enrollments if str(e.section_id) == request.GET["section"]]
    if request.GET.get("group"):
        enrollments = [e for e in enrollments if str(e.group_id) == request.GET["group"]]
    enrollments.sort(key=lambda e: (e.section.name if e.section else "", e.roll or 10 ** 6, e.student.name))
    allowed = allowed_subjects(exam, enrollments)
    subjects = {}
    for m in allowed.values():
        subjects.update(m)
    ordered = sorted(subjects.values(), key=lambda s: (s.sort_order, s.code))
    marks = {}
    for m in Mark.objects.filter(exam=exam, enrollment__in=enrollments):
        marks.setdefault(m.enrollment_id, {})[m.subject_id] = {
            "v": {k: (float(v) if v is not None else None) for k, v in m.values().items()}, "a": m.absent}
    return JsonResponse({
        "exam": {"id": exam.id, "name": exam.name, "published": exam.is_published},
        "subjects": [{"id": s.id, "code": s.code, "name": s.name, "comps": s.components, "total": s.total_marks}
                     for s in ordered],
        "students": [{"id": e.id, "roll": e.roll, "name": e.student.name, "sid": e.student.student_id,
                      "section": e.section.name if e.section else "", "group": e.group.name if e.group else "",
                      "fourth": e.fourth_subject_id, "subjects": list(allowed[e.id].keys()),
                      "marks": marks.get(e.id, {})} for e in enrollments]})


@login_required
@require_POST
def marks_save(request, pk):
    exam = _exam(pk)
    if exam.is_published and not request.user.is_admin_role:
        return HttpResponseForbidden("This exam is published; only the administrator can change marks.")
    try:
        payload = json.loads(request.body)
        entries = payload["entries"]
    except (ValueError, KeyError):
        return JsonResponse({"ok": False, "error": "Bad request"}, status=400)
    result = save_entries(exam, entries, user=request.user)
    return JsonResponse({"ok": not result["errors"], **result})


@login_required
def marks_sheet(request, pk):
    return exports.marks_sheet_xlsx(_exam(pk))


@login_required
@require_POST
def marks_import(request, pk):
    exam = _exam(pk)
    if exam.is_published and not request.user.is_admin_role:
        return HttpResponseForbidden("This exam is published.")
    f = request.FILES.get("file")
    if not f:
        messages.error(request, "Choose a CSV or Excel file first.")
        return redirect("marks_entry", pk=pk)
    try:
        report = imports.import_marks(imports.read_rows(f), exam, user=request.user)
    except Exception as exc:
        messages.error(request, f"Could not read the file: {exc}")
        return redirect("marks_entry", pk=pk)
    msg = f"Imported {report['saved']} subject mark record(s)."
    if report["errors"]:
        msg += f" {len(report['errors'])} problem(s): " + "; ".join(e["message"] for e in report["errors"][:4])
    (messages.warning if report["errors"] else messages.success)(request, msg)
    return redirect("marks_entry", pk=pk)


# ------------------------------------------------------------------ results
def _filter_results(request, results):
    g = request.GET
    out = []
    q = (g.get("q") or "").strip().lower()
    for r in results:
        e = r["enrollment"]
        if g.get("section") and str(e.section_id) != g["section"]:
            continue
        if g.get("group") and str(e.group_id) != g["group"]:
            continue
        if g.get("status") and r["status"] != g["status"]:
            continue
        if q and q not in r["student"].name.lower() and q != str(e.roll) and q not in r["student"].student_id.lower():
            continue
        out.append(r)
    return out


@login_required
def results_index(request):
    session = get_view_session(request)
    exams = []
    for exam in Exam.objects.filter(session=session).select_related("school_class", "session"):
        entered, expected = expected_mark_count(exam)
        exams.append({"exam": exam, "entered": entered, "expected": expected,
                      "pct": round(entered / expected * 100) if expected else 0})
    return render(request, "school/results/index.html", {"exams": exams, "page": "results"})


@login_required
def results_exam(request, pk):
    exam = _exam(pk)
    results, st = compute_exam_results(exam)
    stats = summarize(results)
    shown = _filter_results(request, results)
    sort = request.GET.get("sort", "roll")
    if sort == "merit":
        shown.sort(key=lambda r: (r["merit_class"] is None, r["merit_class"] or 0))
    elif sort == "gpa":
        shown.sort(key=lambda r: (-r["gpa"], -r["total"]))
    return render(request, "school/results/exam.html", {
        "exam": exam, "results": shown, "stats": stats, "st": st, "sections": Section.objects.filter(school_class=exam.school_class),
        "groups": Group.objects.filter(enrollments__school_class=exam.school_class, enrollments__session=exam.session).distinct(),
        "f": request.GET, "sort": sort, "page": "results"})


@login_required
def result_detail(request, pk, enrollment_id):
    exam = _exam(pk)
    results, st = compute_exam_results(exam)
    res = next((r for r in results if r["enrollment"].id == enrollment_id), None)
    if not res:
        raise Http404("Student is not in this exam.")
    return render(request, "school/results/detail.html", {"exam": exam, "r": res, "st": st, "scale": st["scale"],
                                                          "page": "results"})


@login_required
def result_export(request, pk, fmt):
    exam = _exam(pk)
    results, st = compute_exam_results(exam)
    results = _filter_results(request, results)
    if fmt == "xlsx":
        return exports.results_xlsx(exam, results, st)
    if fmt == "csv":
        return exports.results_csv(exam, results, st)
    if fmt == "pdf":
        return exports.results_pdf(exam, results, st)
    raise Http404
