"""NCTB-style result computation (all rules configurable from Settings / Exam).

Rules implemented
-----------------
* A subject passes when total % >= pass mark (default 33) AND, if "pass each component separately" is on,
  every pass rule of the subject (Written / MCQ / Practical ...) reaches its minimum.
  Minimums are the official 33% values stored on the subject; if the pass mark is changed to another value
  they are recalculated as ceil(component max x pass% / 100).
* Bangla 1st+2nd and English 1st+2nd are ONE grading unit of 200 marks (combined pass = 66 at 33%).
  Component rules are summed across both papers.
* A 4th (optional) subject never fails a student; only the grade point above the threshold (2.00) is added
  to the GPA, and its marks are listed separately (not added to the total marks).
* Any compulsory unit with F (or absent) -> status "Failed", GPA 0.00.
* A compulsory subject with no marks entered -> "Incomplete" (so partly entered sheets are not marked Failed).
"""
from collections import defaultdict

from ..constants import COMBINED_PAIRS, COMP_KEYS, COMP_LABELS, COMP_SHORT, NCTB_PASS_PERCENT
from ..models import ClassSubject, Enrollment, Mark, SchoolConfig

SECOND_PAPERS = set(COMBINED_PAIRS.values())


def _ceil_pct(maximum, pct):
    return -(-(maximum * pct) // 100)


# ---------------------------------------------------------------------- settings
def exam_settings(exam, config=None):
    config = config or SchoolConfig.get()
    require = exam.require_component_pass
    return {
        "pass_pct": exam.pass_mark or config.pass_percent,
        "require_components": config.require_component_pass if require is None else require,
        "scale": exam.grading_scale or config.grading_scale,
        "fourth_threshold": float(config.fourth_subject_threshold),
    }


def grade_for_percent(pct, scale, pass_pct):
    """(grade, gp) for a percentage, honouring a custom pass mark."""
    if pct + 1e-9 < pass_pct:
        return "F", 0.0
    rows = sorted(scale, key=lambda r: -r["min"])
    for row in rows:
        if pct + 1e-9 >= row["min"]:
            if row["grade"] == "F":
                passing = sorted((r for r in scale if r["grade"] != "F"), key=lambda r: r["min"])
                if passing:
                    return passing[0]["grade"], passing[0]["gp"]
            return row["grade"], row["gp"]
    return "F", 0.0


def grade_for_gpa(gpa, scale):
    if gpa <= 0:
        return "F"
    for row in sorted(scale, key=lambda r: -r["gp"]):
        if row["grade"] != "F" and gpa + 1e-9 >= row["gp"]:
            return row["grade"]
    return "F"


# ---------------------------------------------------------------------- subjects of a student
def class_subjects_for(school_class):
    return list(ClassSubject.objects.filter(school_class=school_class, is_enabled=True, subject__is_active=True)
                .select_related("subject", "group").order_by("subject__sort_order", "subject__code"))


def subjects_for_enrollment(enrollment, class_subjects):
    """Subjects (ClassSubject rows) this student sits: group, religion and 4th-subject aware."""
    chosen, seen = [], set()
    for cs in class_subjects:
        if cs.group_id and cs.group_id != enrollment.group_id:
            continue
        subj = cs.subject
        if subj.religion and subj.religion != enrollment.student.religion:
            continue
        if cs.is_optional and enrollment.fourth_subject_id != subj.id:
            continue
        if subj.id in seen:
            continue
        seen.add(subj.id)
        chosen.append(cs)
    return chosen


# ---------------------------------------------------------------------- one subject / one unit
def _subject_row(subject, mark):
    absent = bool(mark and mark.absent)
    raw = mark.values() if mark else {k: None for k in COMP_KEYS}
    entered = bool(mark) and (absent or any(v is not None for v in raw.values()))
    vals = {k: (0.0 if (absent or raw[k] is None) else float(raw[k])) for k in COMP_KEYS}
    comps = [{"key": c["key"], "label": c["label"], "short": COMP_SHORT[c["key"]], "max": c["max"],
              "value": vals[c["key"]], "blank": (raw[c["key"]] is None and not absent)}
             for c in subject.components]
    return {"subject": subject, "code": subject.code, "name": subject.name, "name_bn": subject.name_bn,
            "entered": entered, "absent": absent, "vals": vals, "comps": comps,
            "total": sum(vals.values()), "max": subject.total_marks}


def _rule_min(rule, subject, pass_pct):
    if pass_pct == NCTB_PASS_PERCENT:
        return rule["min"]
    return _ceil_pct(sum(subject.maxes[k] for k in rule["keys"]), pass_pct)


def _components_ok(members, pass_pct):
    if len(members) == 1:
        m = members[0]
        for rule in m["subject"].pass_rules or []:
            if sum(m["vals"][k] for k in rule["keys"]) + 1e-9 < _rule_min(rule, m["subject"], pass_pct):
                return False
        return True
    # combined papers: group by rule label, sum values and maxima across the papers
    got, cap = defaultdict(float), defaultdict(int)
    for m in members:
        for rule in m["subject"].pass_rules or []:
            got[rule["label"]] += sum(m["vals"][k] for k in rule["keys"])
            cap[rule["label"]] += sum(m["subject"].maxes[k] for k in rule["keys"])
    return all(got[l] + 1e-9 >= _ceil_pct(cap[l], pass_pct) for l in cap)


def _grade_unit(members, st, is_fourth):
    total = sum(m["total"] for m in members)
    mx = sum(m["max"] for m in members)
    pct = (total / mx * 100) if mx else 0.0
    entered = all(m["entered"] for m in members)
    absent = any(m["absent"] for m in members)
    passed = bool(entered and not absent and mx and total * 100 + 1e-9 >= st["pass_pct"] * mx)
    if passed and st["require_components"]:
        passed = _components_ok(members, st["pass_pct"])
    grade, gp = grade_for_percent(pct, st["scale"], st["pass_pct"]) if passed else ("F", 0.0)
    return {"members": members, "total": total, "max": mx, "percent": round(pct, 2), "grade": grade, "gp": gp,
            "passed": passed, "entered": entered, "absent": absent, "is_fourth": is_fourth}


# ---------------------------------------------------------------------- one student
def compute_result(enrollment, exam, st, class_subjects, marks_by_subject):
    applicable = subjects_for_enrollment(enrollment, class_subjects)
    rows = {}
    for cs in applicable:
        r = _subject_row(cs.subject, marks_by_subject.get(cs.subject_id))
        r["is_fourth"] = cs.is_optional
        rows[cs.subject.code] = r

    units = []
    for code, r in rows.items():
        if code in SECOND_PAPERS and any(COMBINED_PAIRS.get(p) == code and p in rows for p in COMBINED_PAIRS):
            continue
        pair = COMBINED_PAIRS.get(code)
        members = [r] + ([rows[pair]] if pair in rows else [])
        units.append(_grade_unit(members, st, r["is_fourth"]))

    compulsory = [u for u in units if not u["is_fourth"]]
    fourth = [u for u in units if u["is_fourth"]]
    failed = [u["members"][0]["name"] if len(u["members"]) == 1 else
              " + ".join(m["name"] for m in u["members"]) for u in compulsory if u["entered"] and not u["passed"]]
    incomplete = any(not u["entered"] for u in compulsory)
    if failed:
        status = "Failed"
    elif incomplete or not compulsory:
        status = "Incomplete"
    else:
        status = "Passed"

    gpa = 0.0
    if status == "Passed":
        top = max((r["gp"] for r in st["scale"]), default=5.0)
        bonus = sum(max(u["gp"] - st["fourth_threshold"], 0) for u in fourth if u["passed"])
        gpa = min(round((sum(u["gp"] for u in compulsory) + bonus) / len(compulsory), 2), top)

    out_rows = []
    for u in units:
        for i, m in enumerate(u["members"]):
            out_rows.append({**m, "unit": u, "combined": len(u["members"]) > 1, "first_in_unit": i == 0,
                             "span": len(u["members"]), "unit_grade": u["grade"], "unit_gp": u["gp"],
                             "unit_percent": u["percent"], "unit_total": u["total"], "unit_max": u["max"],
                             "passed": u["passed"]})
    out_rows.sort(key=lambda r: (r["is_fourth"], r["subject"].sort_order, r["code"]))

    total = sum(u["total"] for u in compulsory)
    full = sum(u["max"] for u in compulsory)
    return {
        "enrollment": enrollment, "student": enrollment.student, "exam": exam,
        "rows": out_rows, "units": units, "total": total, "full": full,
        "percent": round(total / full * 100, 2) if full else 0.0,
        "fourth_total": sum(u["total"] for u in fourth), "fourth_max": sum(u["max"] for u in fourth),
        "has_fourth": bool(fourth), "gpa": gpa,
        "grade": grade_for_gpa(gpa, st["scale"]) if status == "Passed" else ("F" if status == "Failed" else "-"),
        "status": status, "failed": failed, "incomplete": incomplete,
        "merit_class": None, "merit_section": None,
        "by_code": {r["code"]: r for r in out_rows},
    }


# ---------------------------------------------------------------------- a whole class
def compute_exam_results(exam):
    """Results for every active student of the exam's class in the exam's session, with merit positions."""
    config = SchoolConfig.get()
    st = exam_settings(exam, config)
    enrollments = list(Enrollment.objects.filter(session=exam.session, school_class=exam.school_class, is_active=True)
                       .select_related("student", "section", "group", "school_class", "fourth_subject"))
    class_subjects = class_subjects_for(exam.school_class)
    marks = defaultdict(dict)
    for m in Mark.objects.filter(exam=exam):
        marks[m.enrollment_id][m.subject_id] = m
    results = [compute_result(e, exam, st, class_subjects, marks.get(e.id, {})) for e in enrollments]

    passed = sorted((r for r in results if r["status"] == "Passed"),
                    key=lambda r: (-r["gpa"], -r["total"], r["enrollment"].roll or 10 ** 6, r["student"].name))
    per_section = defaultdict(int)
    for i, r in enumerate(passed, 1):
        r["merit_class"] = i
        sid = r["enrollment"].section_id
        per_section[sid] += 1
        r["merit_section"] = per_section[sid]
    results.sort(key=lambda r: (r["enrollment"].section.name if r["enrollment"].section else "",
                                r["enrollment"].roll or 10 ** 6, r["student"].name))
    return results, st


def summarize(results):
    s = {"total": len(results), "passed": 0, "failed": 0, "incomplete": 0, "grades": defaultdict(int)}
    for r in results:
        s[{"Passed": "passed", "Failed": "failed", "Incomplete": "incomplete"}[r["status"]]] += 1
        if r["status"] == "Passed":
            s["grades"][r["grade"]] += 1
    done = s["passed"] + s["failed"]
    s["pass_rate"] = round(s["passed"] / done * 100, 1) if done else 0
    s["grades"] = dict(s["grades"])
    return s


def subject_columns(results):
    """Union of subjects across results (sorted) - used by the single-sheet exports."""
    seen = {}
    for r in results:
        for row in r["rows"]:
            seen.setdefault(row["code"], row["subject"])
    return sorted(seen.values(), key=lambda s: (s.sort_order, s.code))


def expected_mark_count(exam):
    """(entered, expected) subject-mark counts for progress bars."""
    enrollments = list(Enrollment.objects.filter(session=exam.session, school_class=exam.school_class, is_active=True)
                       .select_related("student"))
    cs = class_subjects_for(exam.school_class)
    expected = sum(len(subjects_for_enrollment(e, cs)) for e in enrollments)
    entered = Mark.objects.filter(exam=exam).count()
    return min(entered, expected), expected
