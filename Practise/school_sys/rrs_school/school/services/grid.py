"""Data layer of the Excel-like mark entry grid (all subjects of a class in one window)."""
import random
from decimal import Decimal

from django.db import transaction

from ..models import Mark, SchoolConfig
from . import engine
from .engine import COMP_KEYS, applicable, class_subjects, exam_enrollments, num, subject_spec


def grid_payload(exam, section=None, group=None):
    cfg = SchoolConfig.get()
    pass_pct = exam.pass_mark or cfg.default_pass_mark
    cs_list = class_subjects(exam.school_class)
    enrollments = list(exam_enrollments(exam))
    if section:
        enrollments = [e for e in enrollments if e.section_id == int(section)]
    if group:
        enrollments = [e for e in enrollments if e.group_id == int(group)]
    # Mark entry is keyed by roll: keep the physical sheet order predictable
    # even when students belong to different sections or groups.
    enrollments.sort(key=lambda e: (e.roll is None, e.roll if e.roll is not None else 10 ** 6,
                                    e.section.name if e.section else "", e.group.name if e.group else "",
                                    e.student.name.casefold()))

    students, used = [], {}
    for e in enrollments:
        app = [cs.subject_id for cs in applicable(cs_list, e)]
        for sid in app:
            used[sid] = True
        students.append({"id": e.student_id, "roll": e.roll, "name": e.student.name, "sid": e.student.student_id,
                         "section": e.section.name if e.section else "", "group": e.group.name if e.group else "",
                         "subjects": app, "fourth": e.fourth_subject_id})
    subjects = []
    seen = set()
    for cs in cs_list:
        if cs.subject_id in used and cs.subject_id not in seen:
            seen.add(cs.subject_id)
            sp = subject_spec(cs.subject, exam, pass_pct)
            subjects.append({"id": cs.subject_id, "code": sp["code"], "name": sp["name"], "total": sp["total"],
                             "optional": cs.is_optional, "group": cs.group.name if cs.group_id else "",
                             "components": sp["components"],
                             "pass": {pg: g["pass"] for pg, g in sp["groups"].items()}})
    marks = {}
    for m in Mark.objects.filter(exam=exam, student_id__in=[s["id"] for s in students]):
        marks[f"{m.student_id}:{m.subject_id}"] = {"a": m.absent, **{k: (num(getattr(m, k)) if getattr(m, k) is not None else None) for k in COMP_KEYS}}
    return {"exam": {"id": exam.id, "name": exam.name, "class": exam.school_class.name,
                     "session": exam.session.name, "published": exam.is_published},
            "students": students, "subjects": subjects, "marks": marks}


def _dec(v):
    if v in (None, ""):
        return None
    return Decimal(str(v)).quantize(Decimal("0.1"))


@transaction.atomic
def save_cells(exam, cells):
    """cells: [{s: student_id, j: subject_id, a: bool, v: {cq: 40, short: 8 ...}}] -> (saved, deleted, errors)."""
    cfg = SchoolConfig.get()
    pass_pct = exam.pass_mark or cfg.default_pass_mark
    cs_list = class_subjects(exam.school_class)
    enr = {e.student_id: e for e in exam_enrollments(exam)}
    specs = {cs.subject_id: subject_spec(cs.subject, exam, pass_pct) for cs in cs_list}
    saved = deleted = 0
    errors = []
    for c in cells:
        sid, jid = c.get("s"), c.get("j")
        e = enr.get(sid)
        spec = specs.get(jid)
        label = f"student {sid} / subject {jid}"
        if not e or not spec:
            errors.append({"s": sid, "j": jid, "msg": f"{label}: not part of this exam"})
            continue
        if jid not in {cs.subject_id for cs in applicable(cs_list, e)}:
            errors.append({"s": sid, "j": jid, "msg": f"{e.student.name}: {spec['code']} is not applicable to this student"})
            continue
        vals = c.get("v") or {}
        absent = bool(c.get("a"))
        clean, bad = {}, None
        for comp in spec["components"]:
            raw = vals.get(comp["key"])
            if absent or raw in (None, ""):
                clean[comp["key"]] = None
                continue
            try:
                d = _dec(raw)
            except Exception:
                bad = f"{comp['label']} '{raw}' is not a number"
                break
            if d < 0 or d > Decimal(str(comp["max"])):
                bad = f"{comp['label']} {raw} is outside 0-{comp['max']}"
                break
            clean[comp["key"]] = d
        if bad:
            errors.append({"s": sid, "j": jid, "msg": f"{e.student.name} (roll {e.roll}) {spec['code']}: {bad}"})
            continue
        if not absent and any(v is not None for v in clean.values()):
            for k in clean:  # blank sibling components of a started subject count as 0
                if clean[k] is None:
                    clean[k] = Decimal("0.0")
        if absent:
            clean = {k: None for k in clean}
        if not absent and all(v is None for v in clean.values()):
            deleted += Mark.objects.filter(exam=exam, student_id=sid, subject_id=jid).delete()[0]
            continue
        full = {k: clean.get(k) for k in COMP_KEYS}
        Mark.objects.update_or_create(exam=exam, student_id=sid, subject_id=jid, defaults={**full, "absent": absent})
        saved += 1
    return saved, deleted, errors


@transaction.atomic
def random_fill(exam, seed=None, overwrite=True, fail_rate=0.07, absent_rate=0.004):
    """Realistic random marks for every enrolled student/applicable subject (testing helper)."""
    rng = random.Random(seed)
    cfg = SchoolConfig.get()
    pass_pct = exam.pass_mark or cfg.default_pass_mark
    cs_list = class_subjects(exam.school_class)
    if overwrite:
        Mark.objects.filter(exam=exam).delete()
    existing = set(Mark.objects.filter(exam=exam).values_list("student_id", "subject_id"))
    rows = []
    for e in exam_enrollments(exam):
        ability = min(max(rng.betavariate(5, 2.2), 0.35), 0.98)
        weak = rng.random() < fail_rate
        weak_subjects = set(rng.sample([cs.subject_id for cs in applicable(cs_list, e)], k=rng.choice((1, 2)))) if weak else set()
        for cs in applicable(cs_list, e):
            if (e.student_id, cs.subject_id) in existing:
                continue
            spec = subject_spec(cs.subject, exam, pass_pct)
            if rng.random() < absent_rate:
                rows.append(Mark(student_id=e.student_id, exam=exam, subject=cs.subject, absent=True))
                continue
            factor = ability + rng.gauss(0, 0.08)
            if cs.subject_id in weak_subjects:
                factor = rng.uniform(0.12, 0.32)
            vals = {}
            for comp in spec["components"]:
                bonus = 0.08 if comp["key"] in ("practical", "other") else 0
                p = min(max(factor + bonus + rng.gauss(0, 0.06), 0.05 if cs.subject_id in weak_subjects else 0.25), 1.0)
                vals[comp["key"]] = Decimal(str(round(comp["max"] * p)))
            rows.append(Mark(student_id=e.student_id, exam=exam, subject=cs.subject, **vals))
    Mark.objects.bulk_create(rows, ignore_conflicts=True)
    return len(rows)
