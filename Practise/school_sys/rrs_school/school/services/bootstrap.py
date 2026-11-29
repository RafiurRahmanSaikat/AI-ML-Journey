"""Idempotent creation of the default school structure (runs after migrate, and from seed commands)."""
from datetime import date

from .. import constants as C
from ..models import (AcademicSession, ClassGroup, ClassSubject, Group, SchoolClass, SchoolConfig, Section,
                      Subject)


def sync_subjects(overwrite=False):
    """Create the NCTB subject list. overwrite=True resets distributions to the NCTB defaults."""
    for s in C.SUBJECTS:
        defaults = {"name": s["name"], "name_bn": s["name_bn"], "sort_order": s["sort_order"],
                    "religion": s["religion"], "labels": s["labels"], "pass_rules": s["pass_rules"],
                    **{f"max_{k}": s["max"].get(k, 0) for k in C.COMP_KEYS}}
        if overwrite:
            Subject.objects.update_or_create(code=s["code"], defaults=defaults)
        else:
            Subject.objects.get_or_create(code=s["code"], defaults=defaults)


def ensure_default_structure():
    """Create config, current session, classes 6-10, groups, subjects and the default curriculum."""
    SchoolConfig.get()
    session = AcademicSession.current()
    if SchoolClass.objects.exists():
        return False

    sync_subjects()
    groups = {n: Group.objects.get_or_create(name=n)[0] for n in C.GROUPS}
    subj = {s.code: s for s in Subject.objects.all()}

    for name, level in C.CLASSES:
        cls = SchoolClass.objects.create(name=name, level=level, has_groups=level >= 9)
        Section.objects.get_or_create(school_class=cls, name="A")
        if level <= 8:
            for code in C.COMMON_6_8:
                ClassSubject.objects.get_or_create(school_class=cls, subject=subj[code], group=None)
            for code in C.OPTIONAL_6_8:
                ClassSubject.objects.get_or_create(school_class=cls, subject=subj[code], group=None,
                                                   defaults={"is_optional": True})
            continue
        for gname, group in groups.items():
            ClassGroup.objects.get_or_create(school_class=cls, group=group)
            for code in C.COMMON_9_10 + C.GROUP_SUBJECTS[gname]:
                ClassSubject.objects.get_or_create(school_class=cls, subject=subj[code], group=group)
            for code in C.DISABLED_9_10:
                ClassSubject.objects.get_or_create(school_class=cls, subject=subj[code], group=group,
                                                   defaults={"is_enabled": False})
            for code in C.GROUP_OPTIONAL[gname]:
                ClassSubject.objects.get_or_create(school_class=cls, subject=subj[code], group=group,
                                                   defaults={"is_optional": True})
    ensure_standard_exams(session)
    return True


def ensure_standard_exams(session, classes=None):
    """Create the default exams for a session. Classes 6-9: Half Yearly + Annual. Class 10: Half Yearly,
    Pre-Test (Model), Test Exam. Returns the number created."""
    from ..models import Exam
    created = 0
    for cls in classes or SchoolClass.objects.filter(is_enabled=True):
        for name, typ in C.exam_plan(cls.level):
            _, made = Exam.objects.get_or_create(school_class=cls, name=name, session=session,
                                                 defaults={"exam_type": typ})
            created += int(made)
    return created


def create_session(name, make_current=False):
    year = int(name) if str(name).isdigit() else date.today().year
    s, _ = AcademicSession.objects.get_or_create(
        name=str(name), defaults={"start_date": date(year, 1, 1), "end_date": date(year, 12, 31)})
    if make_current and not s.is_current:
        s.is_current = True
        s.save()
    return s
