import csv
import io

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..constants import COMP_KEYS, COMP_SHORT
from ..models import SchoolConfig
from .marks import allowed_subjects, exam_enrollments
from .result_engine import subject_columns

NAVY, SOFT, RED = "1F3A5F", "E8EEF7", "C0392B"
THIN = Side(style="thin", color="B8C4D6")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _num(v):
    if v is None:
        return None
    return int(v) if float(v) == int(v) else round(float(v), 1)


def _fname(exam, ext):
    safe = "".join(c if c.isalnum() else "-" for c in f"{exam.school_class.name}-{exam.name}-{exam.session.name}")
    return f"result-{safe}.{ext}"


def _subject_cells(subject, res):
    """Cells for one subject of one student: [components..., total, grade, gp]; None when not applicable."""
    row = res["by_code"].get(subject.code)
    n = len(subject.components) + 3
    if row is None:
        return [None] * n
    cells = []
    for c in subject.components:
        if row["absent"]:
            cells.append("AB")
        else:
            comp = next(x for x in row["comps"] if x["key"] == c["key"])
            cells.append(None if comp["blank"] else _num(comp["value"]))
    if row["absent"]:
        cells.append("AB")
    else:
        cells.append(_num(row["total"]) if row["entered"] else None)
    if row["combined"] and not row["first_in_unit"]:
        cells += ["(comb.)", None]
    else:
        cells += [row["unit_grade"] if row["entered"] else None, row["unit_gp"] if row["entered"] else None]
    return cells


def _fixed_head():
    return ["SL", "Merit (Class)", "Merit (Section)", "Roll", "Student ID", "Reg. No", "Name", "Section", "Group"]


def _fixed_cells(i, res):
    e, s = res["enrollment"], res["student"]
    return [i, res["merit_class"], res["merit_section"], e.roll, s.student_id, s.registration_no, s.name,
            e.section.name if e.section else "", e.group.name if e.group else ""]


def _tail_head():
    return ["Total Marks", "Full Marks", "Percent", "GPA", "Grade", "Result", "4th Subject", "4th Subject Marks",
            "Failed / Missing"]


def _tail_cells(res):
    fourth = next((r for r in res["rows"] if r["is_fourth"]), None)
    return [_num(res["total"]), res["full"], res["percent"], res["gpa"] if res["status"] == "Passed" else None,
            res["grade"], res["status"], fourth["name"] if fourth else "",
            _num(res["fourth_total"]) if fourth else "",
            ", ".join(res["failed"])]


# ---------------------------------------------------------------------- Excel (single sheet)
def results_xlsx(exam, results, st):
    cfg = SchoolConfig.get()
    subjects = subject_columns(results)
    wb = Workbook()
    ws = wb.active
    ws.title = "Result"

    fixed, tail = _fixed_head(), _tail_head()
    ncols = len(fixed) + sum(len(s.components) + 3 for s in subjects) + len(tail)
    ws.cell(1, 1, cfg.name).font = Font(bold=True, size=14, color=NAVY)
    ws.cell(2, 1, f"{exam.name} {exam.session.name} - Class {exam.school_class.name}   |   "
                  f"Pass mark {st['pass_pct']}%   |   Students: {len(results)}").font = Font(size=10, color="555555")
    ws.cell(3, 1, "Bangla (101+102) and English (107+108) are graded as one combined subject. "
                  "4th subject marks are not added to Total Marks.").font = Font(italic=True, size=9, color="777777")

    top, sub = 5, 6
    fill = PatternFill("solid", fgColor=NAVY)
    fill2 = PatternFill("solid", fgColor=SOFT)
    white = Font(bold=True, color="FFFFFF", size=10)
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)

    col = 1
    for h in fixed:
        ws.cell(top, col, h)
        ws.merge_cells(start_row=top, start_column=col, end_row=sub, end_column=col)
        col += 1
    for s in subjects:
        w = len(s.components) + 3
        ws.cell(top, col, f"{s.name} ({s.code})")
        ws.merge_cells(start_row=top, start_column=col, end_row=top, end_column=col + w - 1)
        for j, c in enumerate(s.components):
            ws.cell(sub, col + j, c["label"] if len(c["label"]) <= 14 else COMP_SHORT[c["key"]])
        ws.cell(sub, col + len(s.components), "Total")
        ws.cell(sub, col + len(s.components) + 1, "Grade")
        ws.cell(sub, col + len(s.components) + 2, "GP")
        col += w
    for h in tail:
        ws.cell(top, col, h)
        ws.merge_cells(start_row=top, start_column=col, end_row=sub, end_column=col)
        col += 1
    for r in (top, sub):
        for c in range(1, ncols + 1):
            cell = ws.cell(r, c)
            cell.fill, cell.font, cell.alignment, cell.border = fill, white, centre, BOX
    ws.row_dimensions[top].height = 32
    ws.row_dimensions[sub].height = 28

    ordered = sorted(results, key=lambda r: (r["merit_class"] is None, r["merit_class"] or 0,
                                              r["enrollment"].roll or 10 ** 6))
    for i, res in enumerate(ordered, 1):
        row = sub + i
        cells = _fixed_cells(i, res)
        for s in subjects:
            cells += _subject_cells(s, res)
        cells += _tail_cells(res)
        for c, v in enumerate(cells, 1):
            cell = ws.cell(row, c, v)
            cell.border = BOX
            cell.alignment = Alignment(horizontal="left" if c == 7 else "center", vertical="center")
        status_cell = ws.cell(row, ncols - 3)
        status_cell.font = Font(bold=True, color=("2E7D32" if res["status"] == "Passed" else RED))
        if i % 2 == 0:
            for c in range(1, ncols + 1):
                ws.cell(row, c).fill = fill2
        # highlight F grades
        col = len(fixed) + 1
        for s in subjects:
            w = len(s.components) + 3
            if ws.cell(row, col + w - 2).value == "F":
                for k in range(col, col + w):
                    ws.cell(row, k).font = Font(color=RED)
            col += w

    ws.freeze_panes = ws.cell(sub + 1, 8)
    ws.auto_filter.ref = f"A{sub}:{get_column_letter(ncols)}{sub + len(ordered)}"
    widths = {1: 5, 2: 9, 3: 9, 4: 6, 5: 14, 6: 14, 7: 30, 8: 8, 9: 9}
    for c in range(1, ncols + 1):
        ws.column_dimensions[get_column_letter(c)].width = widths.get(c, 8)
    ws.column_dimensions[get_column_letter(ncols)].width = 36
    ws.column_dimensions[get_column_letter(ncols - 2)].width = 14
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="{_fname(exam, "xlsx")}"'
    return resp


# ---------------------------------------------------------------------- CSV
def results_csv(exam, results, st):
    subjects = subject_columns(results)
    head = _fixed_head()
    for s in subjects:
        head += [f"{s.name} ({s.code}) {c['label']}" for c in s.components]
        head += [f"{s.name} ({s.code}) Total", f"{s.name} ({s.code}) Grade", f"{s.name} ({s.code}) GP"]
    head += _tail_head()
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{_fname(exam, "csv")}"'
    resp.write("\ufeff")
    w = csv.writer(resp)
    w.writerow(head)
    ordered = sorted(results, key=lambda r: (r["merit_class"] is None, r["merit_class"] or 0,
                                              r["enrollment"].roll or 10 ** 6))
    for i, res in enumerate(ordered, 1):
        cells = _fixed_cells(i, res)
        for s in subjects:
            cells += _subject_cells(s, res)
        cells += _tail_cells(res)
        w.writerow(["" if v is None else v for v in cells])
    return resp


# ---------------------------------------------------------------------- PDF
def results_pdf(exam, results, st):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A3, A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    cfg = SchoolConfig.get()
    subjects = subject_columns(results)
    page = landscape(A3 if len(subjects) > 9 else A4)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=page, leftMargin=8 * mm, rightMargin=8 * mm, topMargin=8 * mm,
                            bottomMargin=8 * mm, title=f"{exam.name} result")
    ss = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=ss["Normal"], fontSize=6.5, leading=7.5, alignment=1)
    left = ParagraphStyle("left", parent=small, alignment=0)
    head_style = ParagraphStyle("h", parent=small, textColor=colors.white, fontName="Helvetica-Bold")

    story = [Paragraph(f"<b>{cfg.name}</b>", ParagraphStyle("t", parent=ss["Title"], fontSize=15, spaceAfter=2)),
             Paragraph(f"{exam.name} {exam.session.name} &nbsp;|&nbsp; Class {exam.school_class.name} &nbsp;|&nbsp; "
                       f"Pass mark {st['pass_pct']}% &nbsp;|&nbsp; Students {len(results)}",
                       ParagraphStyle("s", parent=ss["Normal"], fontSize=9, alignment=1)), Spacer(1, 4 * mm)]

    header = ["Merit", "Roll", "Name", "Sec", "Grp"] + [Paragraph(f"{s.code}<br/>{s.name[:18]}", head_style) for s in subjects] \
             + ["Total", "GPA", "Grade", "Result"]
    header = [Paragraph(h, head_style) if isinstance(h, str) else h for h in header]
    data = [header]
    ordered = sorted(results, key=lambda r: (r["merit_class"] is None, r["merit_class"] or 0,
                                              r["enrollment"].roll or 10 ** 6))
    for res in ordered:
        e = res["enrollment"]
        line = [res["merit_class"] or "-", e.roll or "", Paragraph(res["student"].name, left),
                e.section.name if e.section else "", (e.group.name[:3] if e.group else "")]
        for s in subjects:
            row = res["by_code"].get(s.code)
            if row is None:
                line.append("")
            elif row["absent"]:
                line.append("AB")
            elif not row["entered"]:
                line.append("-")
            else:
                g = row["unit_grade"] if (not row["combined"] or row["first_in_unit"]) else ""
                line.append(Paragraph(f"{_num(row['total'])}<br/><b>{g}</b>", small))
        line += [_num(res["total"]), f"{res['gpa']:.2f}" if res["status"] == "Passed" else "-", res["grade"], res["status"]]
        data.append([Paragraph(str(c), small) if not hasattr(c, "wrap") else c for c in line])

    name_w = 38 * mm
    fixed_w = [10 * mm, 9 * mm, name_w, 8 * mm, 10 * mm]
    avail = page[0] - 16 * mm - sum(fixed_w) - 4 * 12 * mm
    sw = max(min(avail / max(len(subjects), 1), 16 * mm), 9 * mm)
    widths = fixed_w + [sw] * len(subjects) + [12 * mm] * 4
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + NAVY)), ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B8C4D6")),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5FA")])]
    for i, res in enumerate(ordered, 1):
        if res["status"] != "Passed":
            style.append(("TEXTCOLOR", (-1, i), (-1, i), colors.HexColor("#" + RED)))
    t.setStyle(TableStyle(style))
    story.append(t)
    doc.build(story)
    resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{_fname(exam, "pdf")}"'
    return resp


# ---------------------------------------------------------------------- mark-entry sheet (Excel round trip)
def marks_sheet_xlsx(exam):
    """Excel sheet with one row per student and a '<code> <component>' column for every applicable component,
    pre-filled with the marks already saved. Upload it back with 'Import marks'."""
    from ..models import Mark
    enrollments = exam_enrollments(exam)
    enrollments.sort(key=lambda e: (e.section.name if e.section else "", e.roll or 10 ** 6))
    allowed = allowed_subjects(exam, enrollments)
    subjects = {}
    for m in allowed.values():
        subjects.update(m)
    ordered = sorted(subjects.values(), key=lambda s: (s.sort_order, s.code))
    marks = {(m.enrollment_id, m.subject_id): m for m in Mark.objects.filter(exam=exam)}

    wb = Workbook()
    ws = wb.active
    ws.title = "Marks"
    head = ["student_id", "roll", "section", "name", "group"]
    spec = []
    for s in ordered:
        for c in s.components:
            head.append(f"{s.code} {c['key']}")
            spec.append((s, c))
    ws.append(head)
    ws.append(["", "", "", "", "max marks ->"] + [c["max"] for s, c in spec])
    for e in enrollments:
        row = [e.student.student_id, e.roll, e.section.name if e.section else "", e.student.name,
               e.group.name if e.group else ""]
        for s, c in spec:
            if s.id not in allowed[e.id]:
                row.append("x")        # not applicable
                continue
            m = marks.get((e.id, s.id))
            row.append("AB" if (m and m.absent) else (_num(getattr(m, c["key"])) if m else None))
        ws.append(row)
    fill = PatternFill("solid", fgColor=NAVY)
    for c in ws[1]:
        c.fill, c.font = fill, Font(bold=True, color="FFFFFF")
    for c in ws[2]:
        c.font = Font(italic=True, color="777777")
    ws.freeze_panes = "F3"
    ws.column_dimensions["D"].width = 30
    ws.column_dimensions["A"].width = 14
    # the importer ignores the max-marks row because it has no student_id / roll
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="{_fname(exam, "xlsx").replace("result-", "marks-sheet-")}"'
    return resp


# ---------------------------------------------------------------------- people exports / blank templates
STUDENT_TEMPLATE_COLS = ["Student ID", "Roll", "Name", "Name (Bangla)", "Gender", "Date of Birth", "Religion", "Blood Group",
                         "Birth Certificate No", "Class", "Section", "Group", "Registration No", "Father Name",
                         "Father Name (Bangla)", "Father Phone", "Father Occupation", "Mother Name",
                         "Mother Name (Bangla)", "Mother Phone", "Mother Occupation", "Guardian Name", "Guardian Phone",
                         "Phone", "Present Address", "Permanent Address", "Admission Date", "Previous School",
                         "Previous Class", "Sponsor", "4th Subject"]
STAFF_TEMPLATE_COLS = ["Name", "Name (Bangla)", "Designation", "Type", "Subject", "Employee ID", "Gender",
                       "Date of Birth", "Blood Group", "NID", "Mobile", "Email", "Address", "Joining Date", "Qualification"]


def tabular_response(columns, rows, fmt, filename):
    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.append(columns)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=NAVY)
        for r in rows:
            ws.append(r)
        for i in range(1, len(columns) + 1):
            ws.column_dimensions[get_column_letter(i)].width = 18
        ws.freeze_panes = "A2"
        buf = io.BytesIO()
        wb.save(buf)
        resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
        return resp
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    resp.write("\ufeff")
    w = csv.writer(resp)
    w.writerow(columns)
    w.writerows(rows)
    return resp


def students_rows(enrollments):
    rows = []
    for e in enrollments:
        s = e.student
        rows.append([s.student_id, e.roll, s.name, s.name_bn, s.gender, s.dob.isoformat() if s.dob else "", s.religion,
                     s.blood_group, s.birth_certificate_no, e.school_class.name, e.section.name if e.section else "",
                     e.group.name if e.group else "", s.registration_no, s.father_name, s.father_name_bn,
                     s.father_phone, s.father_occupation, s.mother_name, s.mother_name_bn, s.mother_phone,
                     s.mother_occupation, s.guardian_name, s.guardian_phone, s.phone, s.present_address,
                     s.permanent_address, s.admission_date.isoformat() if s.admission_date else "", s.previous_school,
                     s.previous_class, s.sponsor, e.fourth_subject.code if e.fourth_subject else ""])
    return rows


def staff_rows(staff_qs):
    return [[s.name, s.name_bn, s.designation, s.get_kind_display(), s.subject_area, s.employee_id, s.gender,
             s.dob.isoformat() if s.dob else "", s.blood_group, s.nid, s.mobile, s.email, s.address,
             s.joining_date.isoformat() if s.joining_date else "", s.qualification] for s in staff_qs]
