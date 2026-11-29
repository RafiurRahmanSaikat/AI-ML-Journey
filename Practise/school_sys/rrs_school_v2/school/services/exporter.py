"""Result export: one single sheet with every student, all marks, grades, GPA and merit."""
import csv
import io

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..models import SchoolConfig


def _layout(results):
    """Ordered unit layout (union over all students): [{key, label, codes, comps:{code:[(key,label,max)]}}]."""
    layout = {}
    for r in results:
        for u in r["units"]:
            key = tuple(u["codes"]) + (("4th",) if u["is_fourth"] else ())
            if key in layout:
                continue
            comps = {}
            for m in u["members"]:
                comps[m["code"]] = [(c["key"], c["label"], c["max"]) for c in m["spec"]["components"]]
            layout[key] = {"key": key, "codes": u["codes"], "name": u["name"], "fourth": u["is_fourth"],
                           "comps": comps, "max": u["max"]}
    return sorted(layout.values(), key=lambda x: (x["fourth"], x["codes"][0]))


def _unit_for(result, codes):
    for u in result["units"]:
        if u["codes"] == codes:
            return u
    return None


def build_table(results):
    """Return (top_header, sub_header, rows) - flat, spreadsheet-friendly."""
    layout = _layout(results)
    fixed = ["Merit", "Section Merit", "Roll", "Student ID", "Reg No", "Name", "Section", "Group", "Gender"]
    top = [""] * len(fixed)
    sub = list(fixed)
    for L in layout:
        label = f"{L['name']} [{'+'.join(L['codes'])}]" + (" (4th subject)" if L["fourth"] else "")
        span = []
        for code in L["codes"]:
            for k, lab, mx in L["comps"][code]:
                span.append(f"{code} {lab} ({mx})" if len(L["codes"]) > 1 else f"{lab} ({mx})")
            span.append(f"{code} Total" if len(L["codes"]) > 1 else "Total")
        if len(L["codes"]) > 1:
            span.append("Combined Total")
        span += ["Grade", "GP"]
        top += [label] + [""] * (len(span) - 1)
        sub += span
    tail = ["Total Marks", "Full Marks", "GPA", "Grade", "Result", "Failed / Pending"]
    top += [""] * len(tail)
    sub += tail
    rows = []
    for r in results:
        st = r["student"]
        row = [r["merit_class"] or "", r["merit_section"] or "", st["roll"] or "", st["student_id"], st["reg"], st["name"],
               st["section"], st["group"], st["gender"]]
        for L in layout:
            u = _unit_for(r, L["codes"])
            n = sum(len(v) + 1 for v in L["comps"].values()) + (1 if len(L["codes"]) > 1 else 0) + 2
            if not u:
                row += [""] * n
                continue
            for m in u["members"]:
                for k, lab, mx in L["comps"][m["code"]]:
                    v = m["vals"].get(k)
                    row.append("AB" if m["absent"] else ("" if v is None else _n(v)))
                row.append("AB" if m["absent"] else (_n(m["total"]) if m["entered"] else ""))
            if len(L["codes"]) > 1:
                row.append(_n(u["total"]) if u["entered"] else "")
            row += [u["grade"] if u["entered"] else "", u["gp"] if u["entered"] else ""]
        row += [_n(r["grand_total"]), _n(r["full_marks"]), r["gpa"], r["grade"], r["status"],
                ", ".join(r["failed"] or r["incomplete"])]
        rows.append(row)
    return top, sub, rows


def _n(v):
    return int(v) if float(v).is_integer() else round(float(v), 1)


def _title(exam, extra=""):
    cfg = SchoolConfig.get()
    return (cfg.name, f"{exam.name} - {exam.school_class.name} - Session {exam.session.name}{extra}")


def export_response(exam, results, fmt, extra=""):
    base = f"result-{exam.school_class.name}-{exam.name}-{exam.session.name}".replace(" ", "_").replace("/", "-")
    if fmt == "csv":
        top, sub, rows = build_table(results)
        header = [f"{t} | {s}" if t else s for t, s in zip(top, sub)]
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{base}.csv"'
        resp.write("\ufeff")
        w = csv.writer(resp)
        w.writerow(header)
        w.writerows(rows)
        return resp
    if fmt == "xlsx":
        return _xlsx(exam, results, base, extra)
    if fmt == "pdf":
        return _pdf(exam, results, base, extra)
    return HttpResponse("Unsupported format", status=400)


def _xlsx(exam, results, base, extra):
    top, sub, rows = build_table(results)
    wb = Workbook()
    ws = wb.active
    ws.title = "Result"
    school, line = _title(exam, extra)
    ncols = len(sub)
    ws.append([school])
    ws.append([line])
    ws.append([])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=min(ncols, 12))
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=min(ncols, 12))
    ws["A1"].font = Font(bold=True, size=15)
    ws["A2"].font = Font(bold=True, size=11, color="555555")
    hdr_row = 4
    ws.append(top)
    ws.append(sub)
    thin = Side(style="thin", color="C9CFDB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    fill_a, fill_b = PatternFill("solid", fgColor="1F3A5F"), PatternFill("solid", fgColor="2C5282")
    start = None
    for i in range(1, ncols + 1):  # merge subject group headers
        v = top[i - 1]
        if v:
            if start is not None:
                ws.merge_cells(start_row=hdr_row, start_column=start, end_row=hdr_row, end_column=i - 1)
            start = i
        elif start is not None and i > ncols - 6 - 0 and False:
            pass
    # close last group (before tail columns)
    tail_start = ncols - 6 + 1
    if start is not None and start < tail_start:
        ws.merge_cells(start_row=hdr_row, start_column=start, end_row=hdr_row, end_column=tail_start - 1)
    for c in range(1, ncols + 1):
        for rr, fill in ((hdr_row, fill_a), (hdr_row + 1, fill_b)):
            cell = ws.cell(rr, c)
            cell.fill, cell.font = fill, Font(bold=True, color="FFFFFF", size=9)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = border
    ws.row_dimensions[hdr_row + 1].height = 42
    red = Font(color="B42318", bold=True)
    for r in rows:
        ws.append(r)
    sub_idx = {name: i for i, name in enumerate(sub)}
    result_col = ncols - 2
    for row in ws.iter_rows(min_row=hdr_row + 2, max_row=ws.max_row):
        for cell in row:
            cell.border = border
            if cell.column > 6:
                cell.alignment = Alignment(horizontal="center")
        status = row[result_col - 1].value
        if status != "Passed":
            row[result_col - 1].font = red
        if row[ncols - 3].value in ("F", 0, 0.0) and status == "Failed":
            row[ncols - 3].font = red
    widths = {1: 7, 2: 9, 3: 6, 4: 14, 5: 16, 6: 28, 7: 8, 8: 12, 9: 7}
    for c in range(1, ncols + 1):
        ws.column_dimensions[get_column_letter(c)].width = widths.get(c, 9)
    ws.column_dimensions[get_column_letter(ncols)].width = 30
    ws.freeze_panes = ws.cell(hdr_row + 2, 7)
    ws.auto_filter.ref = f"A{hdr_row + 1}:{get_column_letter(ncols)}{ws.max_row}"
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="{base}.xlsx"'
    return resp


def _pdf(exam, results, base, extra):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A3, A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    layout = _layout(results)
    page = landscape(A3) if len(layout) > 9 else landscape(A4)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=page, leftMargin=8 * mm, rightMargin=8 * mm, topMargin=10 * mm, bottomMargin=10 * mm,
                            title=base)
    styles = getSampleStyleSheet()
    school, line = _title(exam, extra)
    head = ["Merit", "Roll", "Name", "Sec", "Grp"] + [("+".join(L["codes"]) + ("*" if L["fourth"] else "")) for L in layout] + \
           ["Total", "GPA", "Grade", "Result"]
    sub = ["", "", "", "", ""] + [L["name"][:9] for L in layout] + ["", "", "", ""]
    data = [head, sub]
    for r in results:
        st = r["student"]
        row = [r["merit_class"] or "-", st["roll"] or "", st["name"][:26], st["section"], (st["group"] or "")[:3]]
        for L in layout:
            u = _unit_for(r, L["codes"])
            row.append("" if not u or not u["entered"] else f"{_n(u['total'])} {u['grade']}")
        row += [_n(r["grand_total"]), f"{r['gpa']:.2f}", r["grade"], r["status"]]
        data.append(row)
    avail = page[0] - 16 * mm
    fixed = [26, 24, 118, 20, 30]
    tail = [36, 30, 28, 44]
    each = max((avail - sum(fixed) - sum(tail)) / max(len(layout), 1), 30)
    t = Table(data, repeatRows=2, colWidths=fixed + [each] * len(layout) + tail)
    fs = 6.5 if page[0] > 1000 else 6
    style = [("FONTSIZE", (0, 0), (-1, -1), fs), ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#b8c0d0")),
             ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#1f3a5f")), ("TEXTCOLOR", (0, 0), (-1, 1), colors.white),
             ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("ALIGN", (2, 2), (2, -1), "LEFT"),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ROWBACKGROUNDS", (0, 2), (-1, -1), [colors.white, colors.HexColor("#f3f6fb")])]
    for i, r in enumerate(results, start=2):
        if r["status"] != "Passed":
            style.append(("TEXTCOLOR", (-1, i), (-1, i), colors.HexColor("#b42318")))
    t.setStyle(TableStyle(style))
    doc.build([Paragraph(f"<b>{school}</b>", styles["Title"]), Paragraph(line, styles["Heading4"]),
               Paragraph("Each subject cell shows total marks and grade. * = optional (4th) subject.", styles["Normal"]),
               Spacer(1, 4 * mm), t])
    resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{base}.pdf"'
    return resp
