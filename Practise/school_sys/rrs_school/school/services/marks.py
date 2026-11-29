"""Validated saving of marks (used by the Excel-like grid, the importer and the seed command)."""
from decimal import Decimal, InvalidOperation

from django.db import transaction

from ..constants import COMP_KEYS
from ..models import Enrollment, Mark
from .result_engine import class_subjects_for, subjects_for_enrollment


def _to_decimal(raw):
    if raw is None:
        return None
    if isinstance(raw, str):
        raw = raw.strip()
        if raw == "":
            return None
    try:
        return Decimal(str(raw)).quantize(Decimal("0.1"))
    except (InvalidOperation, ValueError):
        raise ValueError(f"'{raw}' is not a number")


def exam_enrollments(exam):
    return list(Enrollment.objects.filter(session=exam.session, school_class=exam.school_class, is_active=True)
                .select_related("student", "section", "group", "fourth_subject"))


def allowed_subjects(exam, enrollments=None):
    """{enrollment_id: {subject_id: Subject}} - which subjects each student sits (group / religion / 4th aware)."""
    enrollments = enrollments if enrollments is not None else exam_enrollments(exam)
    cs = class_subjects_for(exam.school_class)
    return {e.id: {c.subject_id: c.subject for c in subjects_for_enrollment(e, cs)} for e in enrollments}


@transaction.atomic
def save_entries(exam, entries, user=None, partial=False):
    """entries: [{"enrollment": id, "subject": id, "values": {"cq": 40, ...}, "absent": bool}]

    partial=True only touches the component keys present in "values" (used by imports where blank = unchanged).
    """
    enrollments = exam_enrollments(exam)
    allowed = allowed_subjects(exam, enrollments)
    existing = {(m.enrollment_id, m.subject_id): m for m in Mark.objects.filter(exam=exam)}
    saved = deleted = 0
    errors = []

    for i, e in enumerate(entries):
        eid, sid = int(e.get("enrollment", 0) or 0), int(e.get("subject", 0) or 0)
        subject = allowed.get(eid, {}).get(sid)
        if subject is None:
            errors.append({"index": i, "enrollment": eid, "subject": sid,
                           "error": "Subject does not apply to this student."})
            continue
        absent = bool(e.get("absent"))
        values = e.get("values") or {}
        parsed, bad = {}, None
        for k in COMP_KEYS:
            if k not in values:
                continue
            try:
                v = _to_decimal(values[k])
            except ValueError as exc:
                bad = f"{k}: {exc}"
                break
            if v is not None:
                if subject.maxes[k] == 0:
                    bad = f"{subject.code} has no {k.upper()} component."
                    break
                if v < 0 or v > subject.maxes[k]:
                    bad = f"{k.upper()} {v} is outside 0-{subject.maxes[k]} for {subject.code}."
                    break
            parsed[k] = v
        if bad:
            errors.append({"index": i, "enrollment": eid, "subject": sid, "error": bad})
            continue

        mark = existing.get((eid, sid))
        if absent:
            parsed = {k: None for k in COMP_KEYS}
        if mark is None:
            mark = Mark(enrollment_id=eid, exam=exam, subject=subject)
        for k in COMP_KEYS:
            if k in parsed:
                setattr(mark, k, parsed[k])
            elif not partial and not absent:
                setattr(mark, k, None)
        mark.absent = absent
        mark.updated_by = user

        empty = not mark.absent and all(getattr(mark, k) is None for k in COMP_KEYS)
        if empty:
            if mark.pk:
                mark.delete()
                existing.pop((eid, sid), None)
                deleted += 1
            continue
        mark.save()
        existing[(eid, sid)] = mark
        saved += 1
    return {"saved": saved, "deleted": deleted, "errors": errors}
