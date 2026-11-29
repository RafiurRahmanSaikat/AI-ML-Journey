"""Idempotent first-run setup: school profile, classes, groups, NCTB subjects, curriculum, sessions, exams."""
from datetime import date

from django.conf import settings
from django.db import transaction

from .. import defaults
from ..models import (AcademicSession, ClassGroup, ClassSubject, Exam, Group, SchoolClass, SchoolConfig,
                      Section, Subject, User)


@transaction.atomic
def bootstrap_defaults():
    SchoolConfig.get()
    if not AcademicSession.objects.exists():
        y = date.today().year
        AcademicSession.objects.create(name=str(y), start_date=date(y, 1, 1), end_date=date(y, 12, 31), is_current=True)

    classes = {}
    for name, level in defaults.CLASSES:
        classes[level], _ = SchoolClass.objects.get_or_create(level=level, defaults={"name": name})
    groups = {n: Group.objects.get_or_create(name=n)[0] for n in defaults.GROUPS}
    for level in defaults.GROUP_CLASS_LEVELS:
        for g in groups.values():
            ClassGroup.objects.get_or_create(school_class=classes[level], group=g)

    subjects = {}
    for code, name, bn, cat, rel, comps, overrides, counts in defaults.SUBJECTS:
        subjects[code], _ = Subject.objects.get_or_create(code=code, defaults=dict(
            name=name, name_bn=bn, category=cat, religion=rel, components=comps,
            pass_overrides=overrides, counts_in_result=counts))

    if not ClassSubject.objects.exists():
        for level, cls in classes.items():
            for gname, rows in defaults.curriculum_for(level).items():
                grp = groups[gname] if gname else None
                for code, optional in rows:
                    ClassSubject.objects.get_or_create(school_class=cls, subject=subjects[code], group=grp,
                                                       defaults={"is_optional": optional})
    for cls in classes.values():
        if not cls.sections.exists():
            Section.objects.create(school_class=cls, name="A")

    ensure_standard_exams(AcademicSession.current())

    if not User.objects.exists():
        User.objects.create_superuser("admin", "admin@school.local", settings.DEFAULT_PASSWORD, role="admin",
                                      first_name="School", last_name="Admin")


def ensure_standard_exams(session):
    """Half-yearly + annual for classes 6-9; half-yearly, pre-test (model) and test exam for class 10."""
    created = 0
    for cls in SchoolClass.objects.filter(is_enabled=True):
        for name, etype in defaults.STANDARD_EXAMS.get(cls.level, defaults.STANDARD_EXAMS["default"]):
            _, was_new = Exam.objects.get_or_create(session=session, school_class=cls, name=name,
                                                    defaults={"exam_type": etype})
            created += was_new
    return created
