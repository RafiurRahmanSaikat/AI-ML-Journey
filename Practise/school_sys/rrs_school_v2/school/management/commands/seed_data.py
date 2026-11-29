"""Complete test data for RRS High School.

    python manage.py seed_data              # students (from data/*.csv), staff, logins, 2025 + 2026 exams, random marks
    python manage.py seed_data --reset      # wipe people/marks first (config, subjects, classes are kept)
    python manage.py seed_data --no-marks   # people only
    python manage.py seed_data --demo-students 0   # skip the generated extra students

Every account created here has the password  password123.
"""
import random
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from school import models
from school.services import grid, importer
from school.services.setup import bootstrap_defaults, ensure_standard_exams

STAFF = [
    ("Md. Shahjahan Khan", "head", "Head Master", "shahjahan"),
    ("Taohidul Islam", "staff", "Computer Operator & Office Assistant", "taohidul"),
    ("Ajkar Uddin Sikdar", "teacher", "Assistant Teacher (Islamic Studies)", "ajkar"),
    ("Md. Khalis Miah", "teacher", "Assistant Teacher (English)", "khalis"),
    ("Mitun Debnath", "teacher", "Assistant Teacher (Math)", "mitun"),
    ("Suma Begum", "teacher", "Assistant Teacher (Bangla)", "suma"),
    ("Md. Maynul Islam", "teacher", "Assistant Teacher", "maynul"),
    ("Nusrot Jahan Mohim", "teacher", "Assistant Teacher", "nusrot"),
    ("Rujyna Akther", "teacher", "Assistant Teacher", "rujyna"),
    ("Rafiur Rahman Saikat", "teacher", "Assistant Teacher", "saikat"),
]
SPECIALTY = {"101": "Suma Begum", "102": "Suma Begum", "107": "Md. Khalis Miah", "108": "Md. Khalis Miah",
             "109": "Mitun Debnath", "126": "Mitun Debnath", "111": "Ajkar Uddin Sikdar", "154": "Rafiur Rahman Saikat"}
BLOOD = ["A+", "B+", "O+", "AB+", "A-", "B-", "O-", "AB-"]
PREV_SCHOOLS = ["", "", "", "Thanagaon Govt. Primary School", "Sultanpur Model School", "Cox's Bazar Ideal School",
                "Niyamothpur Govt. Primary School", "Bethkhai Kindergarten", "Gupalpur High School"]
SPONSORS = ["", "", "", "", "", "SOS Children's Village Sylhet", "Zakat Fund Scholarship", "Upobritti Scholarship"]
HINDU_HINTS = ("SUTRADHAR", "DAS", "MALAKAR", "RANI", "CHOWDHURY RANI", "DHOR")
EXTRA_NAMES = ["TASNIM AKTER", "RAFIQUL ISLAM", "SUMAIYA KHANOM", "ARIF HOSSAIN", "NURJAHAN BEGUM", "SABBIR AHMED",
               "MAHBUBA AKTHER", "IMRAN HASAN", "FARZANA YASMIN", "SHAKIL MIAH", "RUMANA BEGUM", "TOWHID UDDIN",
               "JANNATUL MAWA", "ANAMUL HAQUE", "LAMIA SULTANA", "NAYEEM ALI", "SHAMIMA NASRIN", "HABIB ULLAH"]


class Command(BaseCommand):
    help = "Seed complete test data (password for every account: password123)"

    def add_arguments(self, p):
        p.add_argument("--reset", action="store_true", help="delete students, staff, exams' marks and logins first")
        p.add_argument("--no-marks", action="store_true")
        p.add_argument("--demo-students", type=int, default=24, help="extra generated students per class 9/10 group")
        p.add_argument("--seed", type=int, default=2026)
        p.add_argument("--csv", default=str(Path(settings.BASE_DIR) / "data" / "students-list-2026-all-class-all-section.csv"))

    @transaction.atomic
    def handle(self, *a, **o):
        rng = random.Random(o["seed"])
        bootstrap_defaults()
        if o["reset"]:
            models.Mark.objects.all().delete()
            models.Enrollment.objects.all().delete()
            models.Student.objects.all().delete()
            models.Teacher.objects.all().delete()
            models.User.objects.exclude(username="admin").delete()
        cur = models.AcademicSession.current()
        prev, _ = models.AcademicSession.objects.get_or_create(
            name=str(int(cur.name) - 1), defaults={"start_date": date(int(cur.name) - 1, 1, 1), "end_date": date(int(cur.name) - 1, 12, 31)})
        self.stdout.write(f"Sessions: current {cur}, previous {prev}")

        teachers = self.staff()
        self.students_from_csv(o["csv"], cur, rng)
        self.extra_students(cur, rng, o["demo_students"])
        self.assign_groups_and_extras(cur, rng)
        self.curriculum_teachers(teachers)
        self.history(prev, cur, rng)

        ensure_standard_exams(cur)
        ensure_standard_exams(prev)
        if not o["no_marks"]:
            self.marks(cur, prev)
        admin = models.User.objects.filter(username="admin").first()
        if admin:
            admin.set_password(settings.DEFAULT_PASSWORD)
            admin.save()
        self.stdout.write(self.style.SUCCESS(
            f"Done. Students: {models.Student.objects.count()}, enrollments: {models.Enrollment.objects.count()}, "
            f"marks: {models.Mark.objects.count()}. Logins: admin, shahjahan (headmaster), saikat, suma, mitun ... / password123"))

    # ------------------------------------------------------------------ people
    def staff(self):
        out = []
        for name, kind, desig, uname in STAFF:
            t, _ = models.Teacher.objects.get_or_create(name=name, defaults=dict(
                kind=kind, designation=desig, mobile=f"0171{random.randint(1000000, 9999999)}",
                address="Thanagaon, Cox's Bazar", blood_group=random.choice(BLOOD), joining_date=date(2022, 1, 1),
                employee_id=f"T-{len(out) + 1:03d}"))
            if not t.user_id:
                importer.make_login(t, uname)
            out.append(t)
        admin = models.User.objects.filter(username="admin").first()
        if admin:
            admin.role = "admin"
            admin.save(update_fields=["role"])
        for s in models.Section.objects.filter(class_teacher__isnull=True):
            teachers = [t for t in out if t.kind == "teacher"]
            s.class_teacher = teachers[(s.school_class.level + (ord(s.name[0]) - 65)) % len(teachers)]
            s.save()
        return out

    def students_from_csv(self, path, session, rng):
        p = Path(path)
        if not p.exists():
            self.stdout.write(self.style.WARNING(f"CSV not found: {p} - generating demo students only"))
            return
        class _Upload:  # minimal stand-in for an uploaded file
            name = p.name

            def read(self):
                return p.read_bytes()
        rows = importer.read_rows(_Upload())
        # Sections used by the register must exist before import (importer creates them too)
        for r in rows:
            n = importer.s(r.get("name"))
            r["blood_group"] = rng.choice(BLOOD)
            r["birth_certificate_no"] = f"{rng.randint(2006, 2015)}{rng.randint(10 ** 12, 10 ** 13 - 1)}"[:17]
            r["previous_school"] = rng.choice(PREV_SCHOOLS)
            r["sponsor"] = rng.choice(SPONSORS)
            r["religion"] = "Hindu" if any(h in n.upper() for h in HINDU_HINTS) else "Islam"
            r["admission_date"] = date(rng.randint(2022, int(session.name)), rng.randint(1, 3), rng.randint(1, 28)).isoformat()
            if not importer.s(r.get("mobile")):
                r["mobile"] = f"018{rng.randint(10000000, 99999999)}"
            r["permanent_address"] = importer.s(r.get("address")) or "Cox's Bazar"
            r["guardian_name"] = importer.s(r.get("father_name"))
            r["guardian_relation"] = "Father"
            if r.get("group"):
                pass
        rep = importer.import_students(rows, session)
        self.stdout.write(f"CSV import: {rep['created']} created, {rep['updated']} updated, {len(rep['errors'])} errors, {len(rep['warnings'])} warnings")

    def extra_students(self, session, rng, per_group):
        if per_group <= 0:
            return
        groups = list(models.Group.objects.all())
        for lvl in (9, 10):
            cls = models.SchoolClass.objects.get(level=lvl)
            secs = list(cls.sections.all())
            for g in groups:
                for i in range(per_group):
                    name = f"{rng.choice(EXTRA_NAMES).split()[0]} {rng.choice(['AHMED', 'AKTER', 'BEGUM', 'HOSSAIN', 'MIAH'])} {g.name[:3].upper()}{i + 1}"
                    st = models.Student.objects.create(
                        name=name, gender=importer.guess_gender(name), dob=date(2010 - (lvl - 9), rng.randint(1, 12), rng.randint(1, 28)),
                        blood_group=rng.choice(BLOOD), religion=rng.choice(["Islam"] * 9 + ["Hindu"]),
                        father_name=f"MD {rng.choice(['KARIM', 'RAHIM', 'JALAL', 'SALIM'])} MIAH", mother_name="MST " + rng.choice(["RUMA", "SELINA", "NASIMA"]) + " BEGUM",
                        mobile=f"017{rng.randint(10000000, 99999999)}", address="Thanagaon, Cox's Bazar",
                        previous_school=rng.choice(PREV_SCHOOLS), sponsor=rng.choice(SPONSORS),
                        birth_certificate_no=f"{rng.randint(10 ** 16, 10 ** 17 - 1)}", admission_date=date(2023, 1, 10))
                    models.Enrollment.objects.create(student=st, session=session, school_class=cls, group=g,
                                                     section=rng.choice(secs), roll=None)
        # give generated students rolls after the register's rolls
        for e in models.Enrollment.objects.filter(session=session, roll__isnull=True):
            top = models.Enrollment.objects.filter(session=session, school_class=e.school_class, section=e.section).order_by("-roll").first()
            e.roll = (top.roll or 0) + 1 if top and top.roll else 1
            e.save(update_fields=["roll"])

    def assign_groups_and_extras(self, session, rng):
        """Classes 9/10 need a group; 4th subject for every student."""
        groups = {g.name: g for g in models.Group.objects.all()}
        opt = {}
        for cs in models.ClassSubject.objects.filter(is_optional=True, is_enabled=True).select_related("subject", "group", "school_class"):
            opt.setdefault((cs.school_class_id, cs.group_id), []).append(cs.subject)
        for e in models.Enrollment.objects.filter(session=session).select_related("school_class", "student"):
            has_groups = e.school_class.group_settings.filter(is_enabled=True).exists()
            if has_groups and not e.group_id:
                e.group = rng.choices([groups["Science"], groups["Humanities"], groups["Commerce"]], weights=[4, 3, 3])[0]
            if not e.fourth_subject_id:
                choices = opt.get((e.school_class_id, e.group_id), [])
                if choices:
                    e.fourth_subject = rng.choice(choices)
            if not e.section_id:
                e.section = e.school_class.sections.first()
            e.save()
        # rolls missing in the register (a few classes list roll but no section) are left as given

    def curriculum_teachers(self, teachers):
        by_name = {t.name: t for t in teachers}
        others = [t for t in teachers if t.kind == "teacher"]
        for cs in models.ClassSubject.objects.select_related("subject"):
            name = SPECIALTY.get(cs.subject.code)
            cs.teacher = by_name.get(name) or others[int(cs.subject.code) % len(others)]
            cs.save(update_fields=["teacher"])

    def history(self, prev, cur, rng):
        """Previous-session enrollments one class lower, so past sessions exist but stay hidden by default."""
        n = 0
        for e in models.Enrollment.objects.filter(session=cur, school_class__level__gt=6).select_related("school_class", "student"):
            lower = models.SchoolClass.objects.filter(level=e.school_class.level - 1).first()
            if not lower or models.Enrollment.objects.filter(student=e.student, session=prev).exists():
                continue
            group = e.group if lower.group_settings.filter(group=e.group).exists() else None
            sec = lower.sections.filter(name=e.section.name).first() if e.section else None
            models.Enrollment.objects.create(student=e.student, session=prev, school_class=lower, section=sec or lower.sections.first(),
                                             group=group, roll=e.roll, fourth_subject=e.fourth_subject if lower.level in (6, 7, 8) or group else None)
            n += 1
        self.stdout.write(f"Previous-session enrollments: {n}")

    # ------------------------------------------------------------------ marks
    def marks(self, cur, prev):
        for sess, types in ((prev, None), (cur, ("half_yearly",))):
            for ex in models.Exam.objects.filter(session=sess).select_related("school_class"):
                if types and ex.exam_type not in types:
                    continue
                if not types and ex.exam_type not in ("half_yearly", "annual", "test", "pre_test"):
                    continue
                n = grid.random_fill(ex, seed=ex.pk)
                ex.is_published = True
                ex.save(update_fields=["is_published"])
                self.stdout.write(f"  marks: {ex} -> {n} rows")
