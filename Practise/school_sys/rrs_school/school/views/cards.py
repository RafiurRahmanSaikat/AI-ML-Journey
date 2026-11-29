import base64
import io
from datetime import date

import qrcode
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render

from ..context_processors import get_view_session
from ..models import Enrollment, Exam, SchoolClass, Section, Staff, Student
from ..services.result_engine import (class_subjects_for, compute_exam_results, subjects_for_enrollment)

KINDS = {
    "id-card": {"label": "Student ID card", "template": "id_card", "who": "student", "grid": True, "blank_n": 8,
                "note": "86 x 54 mm, 8 per A4 page"},
    "staff-id": {"label": "Teacher / staff ID card", "template": "staff_id", "who": "staff", "grid": True, "blank_n": 8,
                 "note": "86 x 54 mm, 8 per A4 page"},
    "admit-card": {"label": "Admit card", "template": "admit_card", "who": "student", "exam": True, "blank_n": 2,
                   "note": "2 per A4 page"},
    "registration": {"label": "Registration card / form", "template": "registration", "who": "student", "blank_n": 1,
                     "note": "1 per A4 page"},
    "testimonial": {"label": "Testimonial", "template": "testimonial", "who": "student", "blank_n": 1,
                    "note": "signed by the Head Master"},
    "transfer": {"label": "Transfer certificate (TC)", "template": "transfer", "who": "student", "blank_n": 1,
                 "note": "leaving certificate"},
    "result-card": {"label": "Result card / marksheet", "template": "result_card", "who": "student", "exam": True,
                    "blank_n": 1, "note": "one exam, all marks and grades"},
    "report-card": {"label": "Progress report card", "template": "report_card", "who": "student", "blank_n": 1,
                    "note": "all exams of the session on one sheet"},
}


def _qr(text):
    img = qrcode.make(text, box_size=4, border=1)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


@login_required
def cards_center(request):
    session = get_view_session(request)
    enrollments = (Enrollment.objects.filter(session=session, is_active=True)
                   .select_related("student", "school_class", "section", "group").order_by("school_class__level", "section__name", "roll"))
    return render(request, "school/cards/center.html", {
        "kinds": KINDS, "classes": SchoolClass.objects.filter(is_enabled=True), "sections": Section.objects.select_related("school_class"),
        "enrollments": enrollments, "staff": Staff.objects.filter(is_active=True),
        "exams": Exam.objects.filter(session=session).select_related("school_class"), "page": "cards"})


@login_required
def cards_print(request, kind):
    meta = KINDS.get(kind)
    if not meta:
        raise Http404
    session = get_view_session(request)
    g = request.GET
    mode = g.get("mode", "blank")
    exam = Exam.objects.filter(pk=g.get("exam")).select_related("school_class", "session").first() if g.get("exam") else None
    items = []
    if meta["template"] == "result_card" and mode != "blank" and not exam:
        from django.contrib import messages
        from django.shortcuts import redirect
        messages.error(request, "Choose an exam for the result card.")
        return redirect("cards")

    if meta["who"] == "staff":
        if mode == "blank":
            items = [{} for _ in range(int(g.get("copies") or meta["blank_n"]))]
        else:
            qs = Staff.objects.filter(is_active=True)
            if mode == "individual":
                qs = qs.filter(pk=g.get("staff"))
            for st in qs:
                items.append({"staff": st, "qr": _qr(f"RRS-STAFF-{st.pk}|{st.name}")})
    else:
        if mode == "blank":
            items = [{} for _ in range(int(g.get("copies") or meta["blank_n"]))]
        else:
            qs = (Enrollment.objects.filter(session=session, is_active=True)
                  .select_related("student", "school_class", "section", "group", "fourth_subject")
                  .order_by("school_class__level", "section__name", "roll"))
            if mode == "individual":
                qs = qs.filter(pk=g.get("enrollment"))
            else:
                if g.get("class"):
                    qs = qs.filter(school_class_id=g["class"])
                if g.get("section"):
                    qs = qs.filter(section_id=g["section"])
                if exam:
                    qs = qs.filter(school_class=exam.school_class)
            results = {}
            if kind == "result-card" and exam:
                res_list, st = compute_exam_results(exam)
                results = {r["enrollment"].id: r for r in res_list}
            elif kind == "report-card":
                results = _progress(qs, session)
            for e in qs:
                it = {"e": e, "s": e.student, "qr": _qr(f"{e.student.student_id}|{e.student.name}|{e.school_class.name}")}
                if kind == "admit-card":
                    cs = class_subjects_for(e.school_class)
                    it["subjects"] = [c.subject for c in subjects_for_enrollment(e, cs)]
                if kind in ("result-card", "report-card"):
                    it["r"] = results.get(e.id)
                items.append(it)
    if mode != "blank" and not items:
        return render(request, "school/cards/empty.html", {"meta": meta, "page": "cards"})
    scale = None
    if kind == "result-card" and exam:
        from ..services.result_engine import exam_settings
        scale = exam_settings(exam)["scale"]
    else:
        from ..models import SchoolConfig
        scale = SchoolConfig.get().grading_scale
    return render(request, f"school/cards/{meta['template']}.html", {
        "items": items, "meta": meta, "kind": kind, "exam": exam, "mode": mode, "blank": mode == "blank",
        "scale": scale, "today": date.today(), "session": session, "blank_rows": range(12), "page": "cards",
        "blank_sheet": mode == "blank"})


def _progress(enrollments, session):
    """{enrollment_id: [ {exam, result}, ... ]} for the progress report card."""
    out = {}
    classes = {e.school_class_id for e in enrollments}
    per_exam = {}
    for exam in Exam.objects.filter(session=session, school_class_id__in=classes).select_related("school_class", "session"):
        res, _ = compute_exam_results(exam)
        per_exam[exam.id] = (exam, {r["enrollment"].id: r for r in res})
    for e in enrollments:
        rows = []
        for exam, by_enr in per_exam.values():
            if exam.school_class_id == e.school_class_id:
                rows.append({"exam": exam, "r": by_enr.get(e.id)})
        out[e.id] = sorted(rows, key=lambda x: x["exam"].id)
    return out
