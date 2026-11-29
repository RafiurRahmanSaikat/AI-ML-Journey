from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.http import HttpResponse
import csv
import io

from . import models
from .permissions import manager_required
from .services import engine, exporter
from .services.sessions import get_active_session

KINDS = {
    "id-card": ("Student ID card", "student"),
    "staff-id-card": ("Staff / teacher ID card", "staff"),
    "admit-card": ("Admit card", "exam"),
    "registration-card": ("Registration card / form", "student"),
    "testimonial": ("Character certificate", "student"),
    "transfer-certificate": ("Transfer certificate", "student"),
    "report-card": ("Academic transcript", "exam"),
}


@login_required
def documents_home(request):
    sess = get_active_session(request)
    return render(
        request,
        "school/documents/home.html",
        {
            "kinds": KINDS,
            "classes": models.SchoolClass.objects.all(),
            "sections": models.Section.objects.all(),
            "groups": models.Group.objects.all(),
            "exams": models.Exam.objects.filter(session=sess).select_related(
                "school_class"
            ),
            "teachers": models.Teacher.objects.filter(is_active=True),
        },
    )


@login_required
def students_json(request):
    sess = get_active_session(request)
    qs = models.Enrollment.objects.filter(session=sess, is_active=True).select_related(
        "student", "section"
    )
    for k in ("school_class", "section", "group"):
        if request.GET.get(k):
            qs = qs.filter(**{f"{k}_id": request.GET[k]})
    return JsonResponse(
        [
            {"id": e.student_id, "label": f"{e.roll or '-'} · {e.student.name}"}
            for e in qs[:400]
        ],
        safe=False,
    )


@login_required
def document_view(request, kind):
    if kind not in KINDS:
        raise Http404
    title, scope = KINDS[kind]
    p = request.GET
    sess = get_active_session(request)
    cfg = models.SchoolConfig.get()
    document_template = models.DocumentTemplate.objects.filter(kind=kind, is_default=True).first()
    exam = (
        models.Exam.objects.select_related("school_class", "session")
        .filter(pk=p.get("exam") or None)
        .first()
    )
    if exam:
        sess = exam.session
    items = []
    blank = bool(p.get("blank"))
    if blank:
        items = [{} for _ in range(max(1, min(int(p.get("copies") or 1), 50)))]
        if scope == "exam" and exam:
            items = [{"exam": exam} for _ in items]
    elif scope == "staff":
        qs = models.Teacher.objects.filter(is_active=True)
        if p.get("teacher"):
            qs = qs.filter(pk=p["teacher"])
        if p.get("kind"):
            qs = qs.filter(kind=p["kind"])
        items = [{"teacher": t} for t in qs]
    else:
        if scope == "exam" and not exam:
            messages.error(request, "Choose an exam for this document.")
            return render(
                request,
                "school/documents/print.html",
                {"items": [], "kind": kind, "title": title},
            )
        qs = models.Enrollment.objects.filter(
            session=sess, is_active=True
        ).select_related(
            "student", "school_class", "section", "group", "fourth_subject"
        )
        if exam:
            qs = qs.filter(school_class=exam.school_class)
        for k in ("school_class", "section", "group"):
            if p.get(k):
                qs = qs.filter(**{f"{k}_id": p[k]})
        if p.get("student"):
            qs = qs.filter(student_id=p["student"])
        enrs = list(qs.order_by("school_class__level", "section__name", "roll"))
        if kind == "report-card":
            ranked = {r["student_pk"]: r for r in engine.compute_exam_results(exam)}
            items = [
                {
                    "enr": e,
                    "student": e.student,
                    "exam": exam,
                    "r": ranked.get(e.student_id),
                }
                for e in enrs
            ]
        else:
            items = [{"enr": e, "student": e.student, "exam": exam} for e in enrs]
    if not items and not blank:
        messages.warning(request, "No records matched the selection.")
    return render(
        request,
        "school/documents/print.html",
        {
            "items": items,
            "kind": kind,
            "title": title,
            "blank": blank,
            "session": sess,
            "today": date.today(),
            "tpl": f"school/documents/{kind}.html",
            "cfg": cfg,
            "cards": kind in ("id-card", "staff-id-card"),
            "serial": p.get("serial", ""),
            "document_template": document_template,
        },
    )


@login_required
def document_export(request, kind, fmt):
    """Download a document selection as a real file instead of invoking browser print."""
    if kind not in KINDS or fmt not in ("csv", "xlsx", "pdf"):
        raise Http404
    title, scope = KINDS[kind]
    sess = get_active_session(request)
    if kind == "report-card" and request.GET.get("exam"):
        exam = get_object_or_404(models.Exam.objects.select_related("school_class", "session"), pk=request.GET["exam"])
        results = engine.compute_exam_results(exam)
        if request.GET.get("student"):
            results = [r for r in results if str(r["student_pk"]) == request.GET["student"]]
        return exporter.export_response(exam, results, fmt, extra=" Report cards")
    if request.GET.get("exam"):
        sess = models.Exam.objects.filter(pk=request.GET["exam"]).values_list("session", flat=True).first() or sess
    qs = models.Enrollment.objects.filter(session=sess, is_active=True).select_related(
        "student", "school_class", "section", "group"
    )
    for key in ("school_class", "section", "group", "student"):
        if request.GET.get(key):
            qs = qs.filter(**{f"{key}_id": request.GET[key]})
    rows = []
    if scope == "staff":
        rows = [("ID", "Name", "Designation", "Mobile")] + [
            (t.pk, t.name, t.designation, t.mobile)
            for t in models.Teacher.objects.filter(is_active=True)
            if not request.GET.get("teacher") or str(t.pk) == request.GET["teacher"]
        ]
    else:
        rows = [("Roll", "Student ID", "Name", "Class", "Section", "Group", "Registration")]
        rows += [(e.roll or "", e.student.student_id, e.student.name, e.school_class.name,
                  e.section.name if e.section else "", e.group.name if e.group else "",
                  e.student.registration_no) for e in qs.order_by("school_class__level", "section__name", "roll")]
    base = f"{kind}-{sess.name}".replace(" ", "-")
    if fmt == "csv":
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{base}.csv"'
        resp.write("\ufeff")
        csv.writer(resp).writerows(rows)
        return resp
    if fmt == "xlsx":
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = title[:31]
        for row in rows:
            ws.append(list(row))
        ws.freeze_panes = "A2"
        buf = io.BytesIO()
        wb.save(buf)
        resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="{base}.xlsx"'
        return resp
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
    from reportlab.lib.units import mm
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm,
                            topMargin=10 * mm, bottomMargin=10 * mm, title=title)
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#245fba")),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b8c5d8")),
                               ("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    doc.build([table])
    resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{base}.pdf"'
    return resp
