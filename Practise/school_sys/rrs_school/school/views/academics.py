import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..constants import COMPONENTS, COMP_KEYS
from ..decorators import admin_required
from ..forms import SubjectForm
from ..models import (ClassGroup, ClassSubject, Group, SchoolClass, Section, Staff, Subject)
from ..context_processors import get_view_session
from ..models import Enrollment
from ..services import bootstrap


@login_required
def academics(request):
    session = get_view_session(request)
    classes = []
    for cls in SchoolClass.objects.all():
        secs = []
        for s in Section.objects.filter(school_class=cls).select_related("class_teacher"):
            secs.append({"s": s, "count": Enrollment.objects.filter(session=session, section=s, is_active=True).count()})
        classes.append({"cls": cls, "sections": secs, "groups": ClassGroup.objects.filter(school_class=cls).select_related("group"),
                        "students": Enrollment.objects.filter(session=session, school_class=cls, is_active=True).count()})
    return render(request, "school/academics/classes.html", {
        "classes": classes, "teachers": Staff.objects.filter(is_active=True), "page": "academics"})


@admin_required
@require_POST
def class_action(request):
    a = request.POST.get("action")
    if a == "toggle_class":
        c = get_object_or_404(SchoolClass, pk=request.POST["id"])
        c.is_enabled = not c.is_enabled
        c.save()
        messages.success(request, f"Class {c.name} {'enabled' if c.is_enabled else 'disabled'}.")
    elif a == "toggle_has_groups":
        c = get_object_or_404(SchoolClass, pk=request.POST["id"])
        c.has_groups = not c.has_groups
        c.save()
        if c.has_groups:
            for g in Group.objects.all():
                ClassGroup.objects.get_or_create(school_class=c, group=g)
        messages.success(request, f"Class {c.name}: groups {'on' if c.has_groups else 'off'}.")
    elif a == "toggle_group":
        cg = get_object_or_404(ClassGroup, pk=request.POST["id"])
        cg.is_enabled = not cg.is_enabled
        cg.save()
        messages.success(request, f"{cg.group} in {cg.school_class} {'enabled' if cg.is_enabled else 'disabled'}.")
    elif a == "add_section":
        c = get_object_or_404(SchoolClass, pk=request.POST["school_class"])
        name = request.POST.get("name", "").strip().upper()[:10]
        if not name:
            messages.error(request, "Enter a section name.")
        else:
            _, made = Section.objects.get_or_create(school_class=c, name=name)
            messages.success(request, f"Section {c.name}-{name} {'added' if made else 'already exists'}.")
    elif a == "set_teacher":
        s = get_object_or_404(Section, pk=request.POST["id"])
        s.class_teacher = Staff.objects.filter(pk=request.POST.get("teacher")).first()
        s.save()
        messages.success(request, f"Class teacher of {s} updated.")
    elif a == "delete_section":
        s = get_object_or_404(Section, pk=request.POST["id"])
        target = Section.objects.filter(pk=request.POST.get("merge_into"), school_class=s.school_class).exclude(pk=s.pk).first()
        with transaction.atomic():
            moved = s.enrollments.update(section=target)
            s.delete()
        messages.success(request, f"Section deleted; {moved} student(s) moved to {target.name if target else 'no section'}.")
    return redirect("academics")


# ------------------------------------------------------------------ subject matrix
def _matrix_columns():
    cols = []
    for cls in SchoolClass.objects.filter(is_enabled=True):
        if cls.has_groups:
            for cg in ClassGroup.objects.filter(school_class=cls, is_enabled=True).select_related("group"):
                cols.append({"cls": cls, "group": cg.group, "label": cg.group.name[:3], "key": f"{cls.id}-{cg.group_id}"})
        else:
            cols.append({"cls": cls, "group": None, "label": "", "key": f"{cls.id}-0"})
    return cols


@login_required
def subject_matrix(request):
    cols = _matrix_columns()
    rows = []
    cs_map = {(c.school_class_id, c.subject_id, c.group_id or 0): c for c in ClassSubject.objects.all()}
    for s in Subject.objects.all():
        cells = []
        for col in cols:
            cs = cs_map.get((col["cls"].id, s.id, col["group"].id if col["group"] else 0))
            state = "off" if (cs is None or not cs.is_enabled) else ("opt" if cs.is_optional else "on")
            cells.append({"key": col["key"], "state": state})
        rows.append({"s": s, "cells": cells})
    class_header = []
    for col in cols:
        if class_header and class_header[-1]["cls"] == col["cls"]:
            class_header[-1]["span"] += 1
        else:
            class_header.append({"cls": col["cls"], "span": 1})
    return render(request, "school/academics/matrix.html", {"cols": cols, "rows": rows, "class_header": class_header,
                                                            "page": "subjects"})


@admin_required
@require_POST
def matrix_toggle(request):
    """JSON: {subject, key:'<classid>-<groupid|0>', state:'off|on|opt'}"""
    try:
        data = json.loads(request.body)
        cls_id, grp_id = (int(x) for x in str(data["key"]).split("-"))
        subject = Subject.objects.get(pk=data["subject"])
        cls = SchoolClass.objects.get(pk=cls_id)
        state = data["state"]
        if state not in ("off", "on", "opt"):
            raise ValueError
    except (KeyError, ValueError, Subject.DoesNotExist, SchoolClass.DoesNotExist, json.JSONDecodeError):
        return JsonResponse({"ok": False}, status=400)
    group = Group.objects.filter(pk=grp_id).first() if grp_id else None
    cs, _ = ClassSubject.objects.get_or_create(school_class=cls, subject=subject, group=group)
    cs.is_enabled = state != "off"
    cs.is_optional = state == "opt"
    cs.save()
    return JsonResponse({"ok": True, "state": state})


# ------------------------------------------------------------------ subject CRUD
def _rules_from_post(post):
    rules = []
    for i in range(4):
        label = post.get(f"rule_label_{i}", "").strip()
        keys = post.getlist(f"rule_keys_{i}")
        try:
            mn = int(post.get(f"rule_min_{i}") or 0)
        except ValueError:
            mn = 0
        if label and keys and mn:
            rules.append({"label": label, "keys": [k for k in keys if k in COMP_KEYS], "min": mn})
    return rules


@admin_required
def subject_edit(request, pk=None):
    subject = get_object_or_404(Subject, pk=pk) if pk else None
    form = SubjectForm(request.POST or None, instance=subject)
    rules = list((subject.pass_rules if subject else []) or [])
    while len(rules) < 4:
        rules.append({"label": "", "keys": [], "min": ""})
    if request.method == "POST":
        new_rules = _rules_from_post(request.POST)
        if form.is_valid():
            problem = None
            for r in new_rules:
                cap = sum(form.cleaned_data.get(f"max_{k}") or 0 for k in r["keys"])
                if r["min"] > cap:
                    problem = f"Pass rule '{r['label']}' minimum {r['min']} is more than its {cap} marks."
            if problem:
                messages.error(request, problem)
            else:
                obj = form.save(commit=False)
                obj.labels = {k: request.POST.get(f"label_{k}", "").strip() for k, _ in COMPONENTS if request.POST.get(f"label_{k}", "").strip()}
                obj.pass_rules = new_rules
                obj.save()
                messages.success(request, f"{obj.name} saved.")
                return redirect("subject_matrix")
        rules = new_rules + [{"label": "", "keys": [], "min": ""}] * (4 - len(new_rules))
    return render(request, "school/academics/subject_form.html", {
        "form": form, "subject": subject, "rules": rules, "components": COMPONENTS,
        "labels": (subject.labels if subject else {}) or {}, "page": "subjects"})


@admin_required
@require_POST
def subject_delete(request, pk):
    s = get_object_or_404(Subject, pk=pk)
    if s.marks.exists():
        messages.error(request, f"{s.name} already has marks. Switch it off in the matrix (or mark it inactive) instead.")
    else:
        s.delete()
        messages.success(request, "Subject deleted.")
    return redirect("subject_matrix")


@admin_required
@require_POST
def subjects_reset(request):
    bootstrap.sync_subjects(overwrite=True)
    messages.success(request, "All subject mark distributions and pass rules were reset to the NCTB defaults.")
    return redirect("subject_matrix")
