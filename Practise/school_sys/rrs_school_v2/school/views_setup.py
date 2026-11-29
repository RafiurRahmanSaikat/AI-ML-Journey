import json

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import forms, models
from .permissions import manager_required
from .services.setup import ensure_standard_exams


@manager_required
def settings_page(request):
    cfg = models.SchoolConfig.get()
    form = forms.ConfigForm(request.POST or None, request.FILES or None, instance=cfg)
    if request.method == "POST":
        errors = []
        scale = []
        for mn, mx, gr, gp in zip(request.POST.getlist("g_min"), request.POST.getlist("g_max"),
                                  request.POST.getlist("g_grade"), request.POST.getlist("g_gp")):
            if not (mn.strip() or gr.strip()):
                continue
            try:
                scale.append({"min": float(mn), "max": float(mx), "grade": gr.strip(), "gp": float(gp)})
            except ValueError:
                errors.append("Grading scale rows need numeric min / max / GP.")
                break
        pairs = {}
        for part in request.POST.get("combined", "").split(","):
            if ":" in part:
                a, b = [x.strip() for x in part.split(":", 1)]
                if a and b:
                    pairs[a] = b
        if scale and not any(r["grade"] == "F" for r in scale):
            errors.append("The grading scale needs an F row.")
        if form.is_valid() and not errors:
            obj = form.save(commit=False)
            if scale:
                obj.grading_scale = sorted(scale, key=lambda r: -r["min"])
            obj.combined_papers = pairs
            obj.save()
            messages.success(request, "School settings saved.")
            return redirect("settings")
        for e in errors:
            messages.error(request, e)
    combined = ", ".join(f"{a}:{b}" for a, b in (cfg.combined_papers or {}).items())
    return render(request, "school/setup/settings.html", {"form": form, "scale": cfg.grading_scale, "combined": combined})


@manager_required
def sessions_page(request):
    form = forms.SessionForm(request.POST or None, prefix="n")
    if request.method == "POST" and request.POST.get("do") == "add" and form.is_valid():
        sess = form.save()
        n = ensure_standard_exams(sess) if form.cleaned_data.get("create_exams") else 0
        messages.success(request, f"Session {sess.name} created" + (f" with {n} standard exams." if n else "."))
        return redirect("sessions")
    if request.method == "POST" and request.POST.get("do") == "current":
        s = get_object_or_404(models.AcademicSession, pk=request.POST.get("id"))
        s.is_current = True
        s.save()
        request.session["session_id"] = s.pk
        messages.success(request, f"{s.name} is now the current academic session (shown by default everywhere).")
        return redirect("sessions")
    if request.method == "POST" and request.POST.get("do") == "delete":
        s = get_object_or_404(models.AcademicSession, pk=request.POST.get("id"))
        if s.is_current or s.enrollments.exists():
            messages.error(request, "Cannot delete the current session or one that has enrolled students.")
        else:
            s.delete()
            messages.success(request, "Session deleted.")
        return redirect("sessions")
    rows = [{"s": s, "students": s.enrollments.count(), "exams": s.exams.count()} for s in models.AcademicSession.objects.all()]
    return render(request, "school/setup/sessions.html", {"rows": rows, "form": form})


@manager_required
def classes_page(request):
    if request.method == "POST":
        do = request.POST.get("do")
        if do == "class":
            c = get_object_or_404(models.SchoolClass, pk=request.POST["id"])
            c.is_enabled = bool(request.POST.get("enabled"))
            c.save()
        elif do == "group":
            cg = get_object_or_404(models.ClassGroup, pk=request.POST["id"])
            cg.is_enabled = bool(request.POST.get("enabled"))
            cg.save()
        elif do == "add_group":
            cls = get_object_or_404(models.SchoolClass, pk=request.POST["school_class"])
            g = get_object_or_404(models.Group, pk=request.POST["group"])
            models.ClassGroup.objects.get_or_create(school_class=cls, group=g)
        elif do == "new_group":
            name = request.POST.get("name", "").strip()
            if name:
                models.Group.objects.get_or_create(name=name)
        elif do == "section":
            sec = get_object_or_404(models.Section, pk=request.POST["id"])
            sec.class_teacher = models.Teacher.objects.filter(pk=request.POST.get("class_teacher") or None).first()
            sec.is_enabled = bool(request.POST.get("enabled"))
            sec.save()
        elif do == "add_section":
            cls = get_object_or_404(models.SchoolClass, pk=request.POST["school_class"])
            name = request.POST.get("name", "").strip().upper()[:10]
            if name:
                models.Section.objects.get_or_create(school_class=cls, name=name)
        elif do == "delete_section":
            sec = get_object_or_404(models.Section, pk=request.POST["id"])
            n = sec.enrollments.count()
            if n:
                messages.error(request, f"Section {sec} has {n} enrolled students - move them first.")
                return redirect("classes")
            sec.delete()
        messages.success(request, "Saved.")
        return redirect("classes")
    classes = models.SchoolClass.objects.prefetch_related("sections__class_teacher", "group_settings__group")
    return render(request, "school/setup/classes.html", {
        "classes": classes, "teachers": models.Teacher.objects.filter(kind="teacher", is_active=True),
        "groups": models.Group.objects.all()})


@manager_required
def subjects_page(request):
    return render(request, "school/setup/subjects.html", {"subjects": models.Subject.objects.all()})


@manager_required
def document_templates_page(request):
    template = models.DocumentTemplate.objects.filter(pk=request.POST.get("id")).first() if request.method == "POST" else None
    form = forms.DocumentTemplateForm(request.POST or None, instance=template)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Document template saved.")
        return redirect("document_templates")
    return render(request, "school/setup/document_templates.html", {
        "form": form, "templates": models.DocumentTemplate.objects.all(),
    })


PG_CHOICES = [("written", "Written (CQ+Short combined)"), ("mcq", "MCQ"), ("practical", "Practical"), ("ca", "Class assessment / project")]
COMP_DEFAULTS = [("cq", "CQ"), ("short", "Short"), ("mcq", "MCQ"), ("practical", "Practical"), ("other", "Other")]


@manager_required
def subject_form(request, pk=None):
    subj = get_object_or_404(models.Subject, pk=pk) if pk else None
    form = forms.SubjectForm(request.POST or None, instance=subj)
    existing = {c["key"]: c for c in (subj.components if subj else [])}
    if request.method == "POST" and form.is_valid():
        comps = []
        raw_components = request.POST.get("components_json", "")
        if raw_components:
            try:
                submitted = json.loads(raw_components)
                for item in submitted:
                    key = str(item.get("key", "")).strip().lower()
                    mxv = float(item.get("max", 0))
                    if key and mxv > 0:
                        comps.append({"key": key, "label": str(item.get("label") or key.title())[:60],
                                      "max": int(mxv) if mxv.is_integer() else mxv,
                                      "pg": str(item.get("pg") or "written")})
            except (TypeError, ValueError, json.JSONDecodeError):
                messages.error(request, "Components must contain valid marks.")
        if not comps:
            for key, default_label in COMP_DEFAULTS:
                mx = request.POST.get(f"max_{key}", "").strip()
                if mx and float(mx) > 0:
                    mxv = float(mx)
                    comps.append({"key": key, "label": request.POST.get(f"label_{key}", "").strip() or default_label,
                                  "max": int(mxv) if mxv.is_integer() else mxv, "pg": request.POST.get(f"pg_{key}", "written")})
        if not comps:
            messages.error(request, "Add at least one mark component.")
        else:
            obj = form.save(commit=False)
            obj.components = comps
            overrides = {}
            for pg, _ in PG_CHOICES:
                v = request.POST.get(f"pass_{pg}", "").strip()
                if v:
                    overrides[pg] = int(float(v))
            obj.pass_overrides = overrides
            obj.save()
            messages.success(request, f"Saved {obj}. Total marks: {obj.total_marks}.")
            return redirect("subjects")
    rows = []
    for key, default_label in COMP_DEFAULTS:
        c = existing.get(key, {})
        rows.append({"key": key, "label": c.get("label", default_label), "max": c.get("max", ""), "pg": c.get("pg", "mcq" if key == "mcq" else "practical" if key == "practical" else "written")})
    return render(request, "school/setup/subject_form.html", {
        "form": form, "subj": subj, "rows": rows, "pg_choices": PG_CHOICES,
        "overrides": (subj.pass_overrides if subj else {})})


@manager_required
@require_POST
def subject_delete(request, pk):
    s = get_object_or_404(models.Subject, pk=pk)
    if s.marks.exists():
        messages.error(request, "This subject has marks. Disable it instead of deleting.")
    else:
        s.delete()
        messages.success(request, "Subject deleted.")
    return redirect("subjects")


@manager_required
def curriculum_page(request):
    cls = models.SchoolClass.objects.filter(pk=request.GET.get("school_class") or request.POST.get("school_class")).first() \
        or models.SchoolClass.objects.first()
    if request.method == "POST":
        do = request.POST.get("do")
        if do == "save":
            for cs in models.ClassSubject.objects.filter(school_class=cls):
                cs.is_enabled = f"en_{cs.id}" in request.POST
                cs.is_optional = f"opt_{cs.id}" in request.POST
                cs.teacher = models.Teacher.objects.filter(pk=request.POST.get(f"t_{cs.id}") or None).first()
                cs.save()
            messages.success(request, "Curriculum saved.")
        elif do == "add":
            subject = get_object_or_404(models.Subject, pk=request.POST["subject"])
            group = models.Group.objects.filter(pk=request.POST.get("group") or None).first()
            models.ClassSubject.objects.get_or_create(school_class=cls, subject=subject, group=group)
            messages.success(request, f"{subject} added to {cls}.")
        elif do == "remove":
            models.ClassSubject.objects.filter(pk=request.POST.get("id"), school_class=cls).delete()
        return redirect(f"{request.path}?school_class={cls.id}")
    rows = models.ClassSubject.objects.filter(school_class=cls).select_related("subject", "group", "teacher") \
        .order_by("group__id", "subject__code")
    return render(request, "school/setup/curriculum.html", {
        "classes": models.SchoolClass.objects.all(), "cls": cls, "rows": rows, "subjects": models.Subject.objects.all(),
        "groups": [cg.group for cg in cls.group_settings.select_related("group")] if cls else [],
        "teachers": models.Teacher.objects.filter(kind="teacher", is_active=True)})
