import json

from django.contrib import messages
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import forms, models
from .permissions import manager_required, marks_required
from .services import engine, exporter, grid
from .services.sessions import get_active_session
from .services.setup import ensure_standard_exams


# ---------------------------------------------------------------- exams
@login_required
def exam_list(request):
    sess = get_active_session(request)
    exams = models.Exam.objects.filter(session=sess).select_related("school_class", "session")
    rows = []
    for ex in exams:
        expected = engine.expected_mark_count(ex)
        entered = ex.marks.count()
        rows.append({"exam": ex, "expected": expected, "entered": entered,
                     "pct": round(entered / expected * 100) if expected else 0})
    return render(request, "school/exams/list.html", {"rows": rows})


@manager_required
def exam_form(request, pk=None):
    sess = get_active_session(request)
    exam = get_object_or_404(models.Exam, pk=pk) if pk else None
    form = forms.ExamForm(request.POST or None, instance=exam, initial={"session": sess})
    pass_pct = (exam.pass_mark if exam and exam.pass_mark else models.SchoolConfig.get().default_pass_mark)
    dist = []
    cls = exam.school_class if exam else None
    if exam:
        seen = set()
        for cs in engine.class_subjects(cls):
            if cs.subject_id in seen:
                continue
            seen.add(cs.subject_id)
            base = cs.subject
            ov = (exam.component_distribution or {}).get(base.code, {})
            dist.append({"subject": base, "comps": [
                {"key": c["key"], "label": c["label"], "default": c["max"], "value": ov.get(c["key"], "")} for c in base.components]})
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if exam:
            cd = {}
            for row in dist:
                for c in row["comps"]:
                    raw = request.POST.get(f"dist__{row['subject'].code}__{c['key']}", "").strip()
                    if raw and float(raw) != float(c["default"]):
                        cd.setdefault(row["subject"].code, {})[c["key"]] = engine.num(float(raw))
            obj.component_distribution = cd
        obj.save()
        messages.success(request, f"Saved {obj}.")
        return redirect("exam_list")
    return render(request, "school/exams/form.html", {"form": form, "exam": exam, "dist": dist})


@manager_required
@require_POST
def exam_delete(request, pk):
    ex = get_object_or_404(models.Exam, pk=pk)
    ex.delete()
    messages.success(request, "Exam and its marks deleted.")
    return redirect("exam_list")


@manager_required
@require_POST
def exam_standard(request):
    n = ensure_standard_exams(get_active_session(request))
    messages.success(request, f"{n} standard exams created." if n else "All standard exams already exist for this session.")
    return redirect("exam_list")


@manager_required
@require_POST
def exam_publish(request, pk):
    ex = get_object_or_404(models.Exam, pk=pk)
    ex.is_published = not ex.is_published
    ex.save(update_fields=["is_published"])
    messages.success(request, f"{ex.name} results {'published' if ex.is_published else 'unpublished'}.")
    return redirect(request.POST.get("next") or "exam_list")


@manager_required
@require_POST
def exam_random_fill(request, pk):
    if not settings.RRS_DEV_MODE:
        return JsonResponse({"error": "Random test marks are disabled outside RRS_DEV_MODE."}, status=403)
    ex = get_object_or_404(models.Exam, pk=pk)
    n = grid.random_fill(ex, overwrite=bool(request.POST.get("overwrite")))
    messages.success(request, f"Test data: {n} random mark rows generated for {ex}.")
    return redirect(request.POST.get("next") or "exam_list")


@manager_required
@require_POST
def exam_clear_marks(request, pk):
    ex = get_object_or_404(models.Exam, pk=pk)
    n = ex.marks.all().delete()[0]
    messages.success(request, f"Cleared {n} mark rows of {ex}.")
    return redirect(request.POST.get("next") or "exam_list")


# ---------------------------------------------------------------- marks grid
@marks_required
def marks_home(request):
    sess = get_active_session(request)
    exams = models.Exam.objects.filter(session=sess).select_related("school_class")
    rows = []
    for ex in exams:
        expected = engine.expected_mark_count(ex)
        entered = ex.marks.count()
        rows.append({"exam": ex, "expected": expected, "entered": entered, "pct": round(entered / expected * 100) if expected else 0})
    return render(request, "school/marks/home.html", {"rows": rows})


@marks_required
def marks_grid(request, pk):
    exam = get_object_or_404(models.Exam.objects.select_related("school_class", "session"), pk=pk)
    cls = exam.school_class
    return render(request, "school/marks/grid.html", {
        "exam": exam, "sections": cls.sections.filter(is_enabled=True),
        "groups": [cg.group for cg in cls.group_settings.filter(is_enabled=True).select_related("group")],
        "sel_section": request.GET.get("section", ""), "sel_group": request.GET.get("group", "")})


@marks_required
def marks_data(request, pk):
    exam = get_object_or_404(models.Exam.objects.select_related("school_class", "session"), pk=pk)
    return JsonResponse(grid.grid_payload(exam, request.GET.get("section") or None, request.GET.get("group") or None))


@marks_required
@require_POST
def marks_save(request, pk):
    exam = get_object_or_404(models.Exam, pk=pk)
    try:
        payload = json.loads(request.body)
    except ValueError:
        return JsonResponse({"error": "Bad request"}, status=400)
    saved, deleted, errors = grid.save_cells(exam, payload.get("cells", []))
    return JsonResponse({"saved": saved, "deleted": deleted, "errors": errors})


# ---------------------------------------------------------------- results
@login_required
def results_home(request):
    sess = get_active_session(request)
    rows = []
    for ex in models.Exam.objects.filter(session=sess).select_related("school_class"):
        expected = engine.expected_mark_count(ex)
        entered = ex.marks.count()
        rows.append({"exam": ex, "expected": expected, "entered": entered, "pct": round(entered / expected * 100) if expected else 0})
    return render(request, "school/results/home.html", {"rows": rows})


def _filtered(request, exam):
    results = engine.compute_exam_results(exam)
    p = request.GET
    out = []
    for r in results:
        st = r["student"]
        if p.get("section") and st["section"] != p["section"]:
            continue
        if p.get("group") and st["group"] != p["group"]:
            continue
        if p.get("gender") and st["gender"] != p["gender"]:
            continue
        if p.get("status") and r["status"] != p["status"]:
            continue
        if p.get("q") and p["q"].lower() not in (st["name"] + " " + st["student_id"]).lower() and p["q"] != str(st["roll"]):
            continue
        out.append(r)
    return results, out


@login_required
def result_detail(request, pk):
    exam = get_object_or_404(models.Exam.objects.select_related("school_class", "session"), pk=pk)
    if not exam.is_published and not request.user.can_enter_marks:
        raise Http404("Results of this exam have not been published yet.")
    allr, rows = _filtered(request, exam)
    layout = exporter._layout(rows) if request.GET.get("detail") else []
    for r in rows:
        umap = {tuple(u["codes"]): u for u in r["units"]}
        r["cells"] = []
        for L in layout:
            u = umap.get(tuple(L["codes"]))
            r["cells"].append("" if not u or not u["entered"] else f'{engine.num(u["total"])} {u["grade"]}')
    cls = exam.school_class
    sec_id = cls.sections.filter(name=request.GET.get("section")).values_list("pk", flat=True).first()
    return render(request, "school/results/detail.html", {
        "exam": exam, "rows": rows, "summary": engine.summarize(allr), "layout": layout,
        "sections": cls.sections.all(), "groups": [cg.group for cg in cls.group_settings.select_related("group")],
        "p": request.GET, "qs": request.GET.urlencode(), "sec_id": sec_id})


@login_required
def result_student(request, pk, student_pk):
    exam = get_object_or_404(models.Exam.objects.select_related("school_class", "session"), pk=pk)
    if not exam.is_published and not request.user.can_enter_marks:
        raise Http404
    res = next((r for r in engine.compute_exam_results(exam) if r["student_pk"] == student_pk), None)
    if not res:
        raise Http404("Student is not enrolled in this exam's class/session.")
    return render(request, "school/results/student.html", {"exam": exam, "r": res})


@login_required
def result_export(request, pk, fmt):
    exam = get_object_or_404(models.Exam.objects.select_related("school_class", "session"), pk=pk)
    if not exam.is_published and not request.user.can_enter_marks:
        raise Http404
    _, rows = _filtered(request, exam)
    return exporter.export_response(exam, rows, fmt)
