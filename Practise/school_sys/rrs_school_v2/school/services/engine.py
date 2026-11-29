"""NCTB result engine.

Rules
-----
* Subject pass  = total >= pass% of subject total  AND  every pass-group (written / MCQ / practical / CA)
  reaches its minimum (default 33% of the group, NCTB table in defaults.PASS_TABLE, override per subject).
  CQ + short answer (+ financial statement) form ONE "written" group - they are not passed separately.
* Bangla 1st+2nd and English 1st+2nd are one 200-mark unit (configurable): combined total >= 66 and each
  pass-group of the combined unit >= the sum of the papers' minimums.
* Grade / GP come from the percentage of the unit using the (editable) grading scale.
* GPA = sum(GP of counted compulsory units) / count  (+ 4th-subject bonus = GP above 2.00 added to the sum).
  A failed compulsory unit => status Failed and GPA 0.00. 4th-subject marks are NOT added to the total.
* Merit: Passed students ordered by GPA, then total marks, then roll.
"""

from decimal import ROUND_HALF_UP, Decimal

from ..defaults import PASS_TABLE
from ..models import ClassSubject, Enrollment, Mark, SchoolConfig

COMP_KEYS = ("cq", "short", "mcq", "practical", "other")


def _ceil_pct(mx, pct):
    return -(-int(mx) * int(pct) // 100)


def default_pass(mx, pct=33):
    mx = int(mx)
    if pct == 33 and mx in PASS_TABLE:
        return PASS_TABLE[mx]
    return _ceil_pct(mx, pct)


def f(v):
    return float(v) if v is not None else 0.0


def num(v):
    return int(v) if float(v).is_integer() else round(float(v), 1)


def subject_spec(subject, exam, pass_pct):
    """Effective components of a subject for an exam (exam overrides applied) + pass thresholds."""
    ov = (exam.component_distribution or {}).get(subject.code, {}) or {}
    comps = []
    for c in subject.components:
        mx = ov.get(c["key"], c["max"])
        try:
            mx = float(mx)
        except TypeError, ValueError:
            mx = c["max"]
        comps.append(
            {"key": c["key"], "label": c["label"], "max": num(mx), "pg": c["pg"]}
        )
    total = num(sum(c["max"] for c in comps))
    groups = {}
    for c in comps:
        groups.setdefault(c["pg"], {"max": 0, "keys": []})
        groups[c["pg"]]["max"] += c["max"]
        groups[c["pg"]]["keys"].append(c["key"])
    over = subject.pass_overrides or {}
    for pg, g in groups.items():
        g["max"] = num(g["max"])
        g["pass"] = (
            int(over[pg])
            if pg in over and over[pg] not in ("", None)
            else default_pass(g["max"], pass_pct)
        )
    return {
        "subject": subject,
        "code": subject.code,
        "name": subject.name,
        "components": comps,
        "total": total,
        "groups": groups,
        "total_pass": default_pass(total, pass_pct),
        "counts": subject.counts_in_result,
    }


def grade_for_percent(pct, scale, passed):
    if not passed:
        return "F", 0.0
    rows = sorted(scale, key=lambda r: -r["min"])
    for r in rows:
        if pct >= r["min"]:
            if r["grade"] == "F":  # pass mark set lower than the lowest passing band
                low = [x for x in rows if x["grade"] != "F"][-1]
                return low["grade"], low["gp"]
            return r["grade"], r["gp"]
    return "F", 0.0


def grade_for_gpa(gpa, scale):
    if gpa <= 0:
        return "F"
    for r in sorted(scale, key=lambda r: -r["gp"]):
        if r["grade"] != "F" and gpa >= r["gp"]:
            return r["grade"]
    return "F"


def round2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def class_subjects(school_class):
    return list(
        ClassSubject.objects.filter(
            school_class=school_class, is_enabled=True, subject__is_enabled=True
        )
        .select_related("subject")
        .order_by("subject__code")
    )


def applicable(cs_list, enr):
    """ClassSubject rows that apply to one enrollment (group, religion, optional subject)."""
    out, seen = [], set()
    religion = enr.student.religion
    for cs in cs_list:
        if cs.subject_id in seen:
            continue
        if cs.group_id and cs.group_id != enr.group_id:
            continue
        if cs.subject.religion and cs.subject.religion != religion:
            continue
        if cs.is_optional and enr.fourth_subject_id != cs.subject_id:
            continue
        seen.add(cs.subject_id)
        out.append(cs)
    return out


def _entered(m):
    return m is not None and (
        m.absent or any(getattr(m, k) is not None for k in COMP_KEYS)
    )


def _member(spec, mark):
    absent = bool(mark and mark.absent)
    entered = _entered(mark)
    vals = {
        c["key"]: (
            None
            if (not entered or absent)
            else (
                None if getattr(mark, c["key"]) is None else f(getattr(mark, c["key"]))
            )
        )
        for c in spec["components"]
    }
    total = sum(v or 0 for v in vals.values())
    return {
        "code": spec["code"],
        "name": spec["name"],
        "spec": spec,
        "vals": vals,
        "total": num(total),
        "max": spec["total"],
        "absent": absent,
        "entered": entered,
    }


def _unit(members, scale, pass_pct, cfg, exam, is_fourth):
    total = sum(m["total"] for m in members)
    mx = sum(m["max"] for m in members)
    pct = (total / mx * 100) if mx else 0
    required_total = sum(m["spec"]["total_pass"] for m in members)
    reasons = []
    if any(m["absent"] for m in members):
        reasons.append("Absent")
    if total < required_total:
        reasons.append(f"Total {num(total)} < {required_total}")
    if exam.require_component_pass:
        need, got = {}, {}
        for m in members:
            for pg, g in m["spec"]["groups"].items():
                need[pg] = need.get(pg, 0) + g["pass"]
                got[pg] = got.get(pg, 0) + sum(m["vals"].get(k) or 0 for k in g["keys"])
        for pg, req in need.items():
            if req and got[pg] < req:
                reasons.append(f"{pg} {num(got[pg])} < {req}")
    passed = not reasons
    grade, gp = grade_for_percent(pct, scale, passed)
    return {
        "members": members,
        "codes": [m["code"] for m in members],
        "name": (
            " + ".join(m["name"] for m in members)
            if len(members) == 1
            else members[0]["name"].rsplit(" ", 2)[0]
        ),
        "total": num(total),
        "max": mx,
        "percent": round(pct, 2),
        "grade": grade,
        "gp": gp,
        "passed": passed,
        "reasons": reasons,
        "is_fourth": is_fourth,
        "counts": all(m["spec"]["counts"] for m in members),
        "entered": all(m["entered"] for m in members),
    }


def compute_result(enr, exam, cs_list, marks, cfg=None):
    """One student's result. `marks` = {subject_id: Mark}."""
    cfg = cfg or SchoolConfig.get()
    scale = exam.grading_scale or cfg.grading_scale
    pass_pct = exam.pass_mark or cfg.default_pass_mark
    pairs = (cfg.combined_papers or {}) if exam.combine_papers else {}
    second = set(pairs.values())

    rows = {}
    for cs in applicable(cs_list, enr):
        spec = subject_spec(cs.subject, exam, pass_pct)
        m = _member(spec, marks.get(cs.subject_id))
        m["is_fourth"] = cs.is_optional
        rows[cs.subject.code] = m

    units = []
    for code in sorted(rows):
        if code in second and any(p == code and k in rows for k, p in pairs.items()):
            continue
        members = [rows[code]]
        if pairs.get(code) in rows:
            members.append(rows[pairs[code]])
        units.append(
            _unit(members, scale, pass_pct, cfg, exam, rows[code]["is_fourth"])
        )

    counted = [u for u in units if not u["is_fourth"] and u["counts"]]
    fourth = [u for u in units if u["is_fourth"]]
    failed = [u["name"] for u in counted if u["entered"] and not u["passed"]]
    incomplete = [u["name"] for u in counted if not u["entered"]]
    if not counted:
        status = "No subjects"
    elif failed:
        status = "Failed"
    elif incomplete:
        status = "Incomplete"
    else:
        status = "Passed"

    gpa = 0.0
    if status == "Passed":
        thr = float(cfg.fourth_subject_threshold)
        bonus = sum(
            max(u["gp"] - thr, 0) for u in fourth if u["entered"] and u["passed"]
        )
        gpa = min(round2((sum(u["gp"] for u in counted) + bonus) / len(counted)), 5.0)
    grand = num(sum(u["total"] for u in units if not u["is_fourth"]))
    full = num(sum(u["max"] for u in units if not u["is_fourth"]))
    st = enr.student
    return {
        "enrollment_id": enr.id,
        "student_pk": st.id,
        "student": {
            "id": st.id,
            "student_id": st.student_id,
            "reg": st.registration_no,
            "name": st.name,
            "name_bn": st.name_bn,
            "roll": enr.roll,
            "section": enr.section.name if enr.section else "",
            "group": enr.group.name if enr.group else "",
            "gender": st.gender,
            "father": st.father_name,
            "mother": st.mother_name,
            "dob": st.dob,
            "class": enr.school_class.name,
        },
        "units": units,
        "rows": rows,
        "grand_total": grand,
        "full_marks": full,
        "gpa": gpa,
        "grade": (
            grade_for_gpa(gpa, scale)
            if status == "Passed"
            else ("F" if status == "Failed" else "-")
        ),
        "status": status,
        "failed": failed,
        "incomplete": incomplete,
        "merit_class": None,
        "merit_section": None,
    }


def exam_enrollments(exam):
    return (
        Enrollment.objects.filter(
            session=exam.session, school_class=exam.school_class, is_active=True
        )
        .select_related("student", "section", "group", "school_class", "fourth_subject")
        .order_by("section__name", "roll", "student__name")
    )


def compute_exam_results(exam):
    """Results for the whole class with class and section merit positions (list, merit order)."""
    cfg = SchoolConfig.get()
    cs_list = class_subjects(exam.school_class)
    enrollments = list(exam_enrollments(exam))
    by_student = {}
    for m in Mark.objects.filter(exam=exam):
        by_student.setdefault(m.student_id, {})[m.subject_id] = m
    results = [
        compute_result(e, exam, cs_list, by_student.get(e.student_id, {}), cfg)
        for e in enrollments
    ]
    key = lambda r: (
        -r["gpa"],
        -r["grand_total"],
        r["student"]["roll"] or 10**6,
        r["student"]["name"],
    )
    passed = sorted([r for r in results if r["status"] == "Passed"], key=key)
    for i, r in enumerate(passed, 1):
        r["merit_class"] = i
    per_section = {}
    for r in passed:
        s = r["student"]["section"]
        per_section[s] = per_section.get(s, 0) + 1
        r["merit_section"] = per_section[s]
    order = {"Passed": 0, "Failed": 1, "Incomplete": 2, "No subjects": 3}
    results.sort(
        key=lambda r: (
            order.get(r["status"], 9),
            r["merit_class"] or 10**6,
            r["student"]["roll"] or 10**6,
        )
    )
    return results


def summarize(results):
    appeared = [r for r in results if r["status"] in ("Passed", "Failed")]
    passed = [r for r in results if r["status"] == "Passed"]
    dist = {}
    for r in passed:
        dist[r["grade"]] = dist.get(r["grade"], 0) + 1
    return {
        "total": len(results),
        "appeared": len(appeared),
        "passed": len(passed),
        "failed": len([r for r in results if r["status"] == "Failed"]),
        "incomplete": len([r for r in results if r["status"] == "Incomplete"]),
        "pass_rate": round(len(passed) / len(appeared) * 100, 1) if appeared else 0,
        "avg_gpa": (
            round(sum(r["gpa"] for r in passed) / len(passed), 2) if passed else 0
        ),
        "top_gpa": max((r["gpa"] for r in passed), default=0),
        "grades": dist,
    }


def expected_mark_count(exam):
    cs_list = class_subjects(exam.school_class)
    return sum(len(applicable(cs_list, e)) for e in exam_enrollments(exam))
